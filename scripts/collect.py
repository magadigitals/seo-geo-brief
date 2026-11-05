"""Capture Google organic rankings and AI Overview evidence as JSON."""
import argparse
from datetime import datetime, timezone
import json
import os
import re
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


class SearchError(Exception):
    pass


def search(key, **params):
    url = "https://serpapi.com/search.json?" + urlencode(dict(params, api_key=key))
    try:
        with urlopen(url, timeout=25) as response:
            data = json.load(response)
    except HTTPError as exc:
        raise SearchError(f"SerpAPI returned HTTP {exc.code}.") from None
    except (URLError, OSError, ValueError):
        raise SearchError("Could not read the SerpAPI response.") from None
    if not isinstance(data, dict) or data.get("error"):
        raise SearchError("SerpAPI rejected the search. Check credentials, quota and parameters.")
    return data


def fields(row, *names):
    return {name: row[name] for name in names if name in row}


def blocks(rows):
    """Preserve claim hierarchy and keep citation indexes on their original nodes."""
    for row in rows:
        block = fields(row, "type", "title", "snippet", "reference_indexes")
        children = list(blocks(row.get("list") or []))
        if children:
            block["list"] = children
        if block:
            yield block


def collect(key, query, country, language, location, device, fresh=False):
    params = dict(engine="google", q=query, gl=country, hl=language, device=device)
    if location:
        params["location"] = location
    if fresh:
        params["no_cache"] = "true"
    serp = search(key, **params)
    overview = serp.get("ai_overview") or {}
    status = "not_returned"
    if overview.get("page_token") and not overview.get("text_blocks"):
        try:
            detail = search(key, engine="google_ai_overview", page_token=overview["page_token"])
            overview = detail.get("ai_overview") or detail
            status = "followup_empty"
        except SearchError:
            status = "followup_failed"
    answer = list(blocks(overview.get("text_blocks") or []))
    refs = [fields(row, "index", "title", "link", "snippet", "source")
            for row in overview.get("references") or []]
    if answer or refs:
        status = "captured" if status != "followup_failed" else "partial"
    elif overview and status == "not_returned":
        status = "present_without_text_or_references"
    organic = [row for row in serp.get("organic_results") or [] if row.get("link")]
    organic.sort(key=lambda row: int(row.get("position", 9999)))
    return {
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "search": params,
        "organic": [fields(row, "position", "title", "link", "snippet") for row in organic[:5]],
        "competitor_candidates": [fields(row, "position", "title", "link", "snippet") for row in organic],
        "people_also_ask": [
            fields(row, "question", "snippet", "title", "link")
            for row in serp.get("related_questions") or [] if row.get("question")
        ],
        "related_searches": [
            row["query"] for row in serp.get("related_searches") or [] if row.get("query")
        ],
        "ai_overview": {"status": status, "blocks": answer, "references": refs},
    }


def relevance_warning(query, organic):
    stop = {"a", "an", "and", "for", "how", "in", "is", "of", "on", "the", "to", "you", "your"}
    terms = set(re.findall(r"\w+", query.casefold())) - stop
    top = organic[:5]
    if not terms or len(top) < 2:
        return False
    matches = sum(len(terms & set(re.findall(r"\w+", (
        row.get("title", "") + " " + row.get("snippet", "")
    ).casefold()))) >= min(2, len(terms)) for row in top)
    return matches < 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keyword")
    parser.add_argument("--country", required=True, help="Google country code, e.g. ng")
    parser.add_argument("--language", default="en")
    parser.add_argument("--location", help="SerpAPI location, e.g. Lagos, Nigeria")
    parser.add_argument("--device", choices=["desktop", "mobile", "tablet"], default="desktop")
    parser.add_argument("--fresh", action="store_true", help="Request a fresh exact-query snapshot")
    args = parser.parse_args()
    key = os.environ.get("SERPAPI_API_KEY")
    if not key:
        credential = Path.home() / ".config" / "seo-geo-brief" / "serpapi-key"
        try:
            key = credential.read_text().strip()
        except OSError:
            pass
    if not key:
        parser.exit(2, "Set SERPAPI_API_KEY or configure the local credential file.\n")
    try:
        evidence = collect(key, args.keyword, args.country, args.language, args.location, args.device, fresh=args.fresh)
    except SearchError as exc:
        parser.exit(1, f"{exc}\n")
    if relevance_warning(args.keyword, evidence["organic"]):
        print("Search relevance warning: few top results share meaningful query terms. Review before using this snapshot.",
              file=sys.stderr)
    # Avoid propagating credentials even if a returned field echoes the request.
    sys.stdout.write(json.dumps(evidence, ensure_ascii=False, indent=2).replace(key, "[redacted]") + "\n")


if __name__ == "__main__":
    main()
