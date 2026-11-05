"""Extract competitor sections from a collect.py snapshot, or read a cited URL."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import re
from urllib.parse import unquote, urldefrag, urljoin, urlsplit
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup


HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
BLOCKS = ("p", "li", "tr", "blockquote")
FORUMS = ("reddit.com", "quora.com", "stackexchange.com")
SCHOLARLY = ("pubmed.ncbi.nlm.nih.gov", "pmc.ncbi.nlm.nih.gov", "arxiv.org",
             "doi.org", "scholar.google.com")
NON_ARTICLES = ("youtube.com", "youtu.be")


def exclusion(url):
    host = urlsplit(url).hostname or ""
    path = urlsplit(url).path.lower()
    for domains, reason in [(FORUMS, "forum"), (SCHOLARLY, "scholarly"),
                            (NON_ARTICLES, "video")]:
        if any(host == domain or host.endswith("." + domain) for domain in domains):
            return reason
    if any(part in path.split("/") for part in ("forum", "forums", "community")):
        return "forum"
    return None


def page_details(soup, root):
    metadata = {}
    keys = {
        "author": "authors", "article:author": "authors", "reviewedby": "reviewers",
        "article:published_time": "published", "article:modified_time": "updated",
    }
    for tag in soup.find_all("meta"):
        name = (tag.get("name") or tag.get("property") or tag.get("itemprop") or "").lower()
        field = keys.get(name)
        if field and tag.get("content"):
            metadata.setdefault(field, []).append(tag["content"])

    def scan(node):
        if isinstance(node, list):
            for item in node:
                scan(item)
        elif isinstance(node, dict):
            for key, field in (("author", "authors"), ("reviewedBy", "reviewers"),
                               ("datePublished", "published"), ("dateModified", "updated")):
                value = node.get(key)
                for item in value if isinstance(value, list) else [value]:
                    if isinstance(item, dict):
                        item = item.get("name")
                    if isinstance(item, str) and item.strip():
                        metadata.setdefault(field, []).append(item)
            scan(node.get("@graph"))
            scan(node.get("mainEntity"))

    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            scan(json.loads(tag.get_text()))
        except ValueError:
            continue
    metadata = {key: list(dict.fromkeys(values)) for key, values in metadata.items()}
    metadata["links"] = [{"text": tag.get_text(" ", strip=True), "url": tag["href"]}
                         for tag in root.select("a[href]")]
    metadata["possible_tools"] = [
        {"tag": tag.name, "label": tag.get("aria-label") or tag.get("title")
         or tag.get_text(" ", strip=True)[:160]}
        for tag in root.select("form, iframe, [role=slider], input[type=range]")
    ]
    return metadata


def fragment_matches(url, sections):
    directive = urlsplit(url).fragment.partition(":~:")[2]
    if not directive:
        return []
    # Keep a location for each block while matching across adjacent text.
    entries = [(section["heading"], block["text"]) for section in sections
               for block in ([{"text": section["heading"]}] if section["heading"] else [])
               + section["blocks"]]
    normalized = [re.sub(r"\s+", " ", text).strip() for _, text in entries]
    haystack = " ".join(normalized)
    offsets = []
    offset = 0
    for value in normalized:
        offsets.append(offset)
        offset += len(value) + 1
    matches = []
    for param in directive.split("&"):
        if not param.startswith("text="):
            continue
        parts = param[5:].split(",")
        prefix = unquote(parts.pop(0)[:-1]) if len(parts) > 1 and parts[0].endswith("-") else ""
        suffix = unquote(parts.pop()[1:]) if len(parts) > 1 and parts[-1].startswith("-") else ""
        start, *rest = [re.sub(r"\s+", " ", unquote(part)).strip() for part in parts]
        result = {"directive": param[5:], "status": "unmatched"}
        if start and len(rest) <= 1:
            start_pattern = r"(?<!\w)" + re.escape(start) + r"(?!\w)"
            end_pattern = r"(?<!\w)" + re.escape(rest[0]) + r"(?!\w)" if rest and rest[0] else None
            hits = []
            for first in re.finditer(start_pattern, haystack, re.I):
                if prefix and not haystack[:first.start()].rstrip().casefold().endswith(prefix.casefold()):
                    continue
                ends = re.compile(end_pattern, re.I).finditer(haystack, first.end()) if end_pattern else [first]
                for last in ends:
                    if suffix and not haystack[last.end():].lstrip().casefold().startswith(suffix.casefold()):
                        continue
                    hits.append((first.start(), last.end()))
                    break
            if len(hits) == 1:
                begin, end = hits[0]
                index = max(i for i, value in enumerate(offsets) if value <= begin)
                result.update(status="matched", heading=entries[index][0],
                              passage=haystack[begin:end],
                              context=haystack[max(0, begin-180):end+180])
            elif hits:
                result["status"] = "ambiguous"
        matches.append(result)
    return matches


def citation_pages(snapshot, browser, report):
    pages = {}
    citations = []
    for ref in snapshot.get("ai_overview", {}).get("references", []):
        url = ref.get("link")
        if not url:
            citations.append({"reference": ref, "text_fragments": []})
            continue
        page_url = urldefrag(url).url
        if page_url not in pages:
            report(f"Reading cited page: {page_url}")
            pages[page_url] = extract(page_url, browser, competitor=False)
            report_page(report, page_url, pages[page_url])
        citations.append({"reference": ref, "page_url": page_url,
                          "text_fragments": fragment_matches(url, pages[page_url].get("sections", []))})
    return {"ai_overview": snapshot.get("ai_overview", {}), "citations": citations, "pages": pages}


def parse(html, competitor):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if competitor and soup.select_one('meta[name="citation_journal_title"], meta[name="citation_doi"]'):
        return {"status": "excluded", "reason": "scholarly publication"}
    if soup.select_one("#challenge-form, #cf-challenge-running") or title.lower() in {
        "just a moment...", "access denied", "attention required! | cloudflare"
    }:
        return {"status": "unavailable", "reason": "access challenge"}
    root = soup.select_one("main article") or soup.find("article")
    root = root or soup.find("main") or soup.find(attrs={"role": "main"}) or soup.body
    if not root:
        return {"status": "unavailable", "reason": "no readable document body"}
    details = page_details(soup, root)
    for tag in root.select("nav, footer, aside, script, style, noscript, form, [hidden]"):
        tag.decompose()
    sections = [{"heading": None, "level": None, "blocks": []}]
    for tag in root.find_all(HEADINGS + BLOCKS):
        if tag.find_parent(BLOCKS):
            continue
        value = tag.get_text(" ", strip=True)
        if not value:
            continue
        if tag.name in HEADINGS:
            sections.append({"heading": value, "level": int(tag.name[1]),
                             "anchor": tag.get("id"), "blocks": []})
        else:
            block = {"type": tag.name, "text": value}
            if tag.name == "tr":
                block["cells"] = [cell.get_text(" ", strip=True)
                                  for cell in tag.find_all(["th", "td"], recursive=False)]
            sections[-1]["blocks"].append(block)
    words = sum(len(block["text"].split()) for section in sections for block in section["blocks"])
    status = "readable" if words >= 80 else "partial" if words else "unavailable"
    if soup.select_one('[itemprop="isAccessibleForFree"][content="false"]'):
        status = "partial" if words else "unavailable"
    return {"status": status, "title": title, "word_count": words, "details": details,
            "sections": [section for section in sections if section["heading"] or section["blocks"]]}


def extract(url, browser, competitor):
    result = {"url": url, "status": "unavailable"}
    attempts = []
    if urlsplit(url).scheme not in ("http", "https"):
        return dict(result, reason="unsupported URL scheme")
    try:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"})
        with urlopen(request, timeout=12) as response:
            destination = response.geturl()
            reason = exclusion(destination) if competitor else None
            if reason:
                return dict(result, final_url=destination, status="excluded", reason=reason)
            if response.headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
                return dict(result, final_url=destination, reason="non-HTML response")
            html = response.read(5_000_001)
            if len(html) > 5_000_000:
                raise ValueError("HTML exceeds extraction limit")
            result.update(parse(html, competitor), final_url=destination, method="html")
        attempts.append("HTML: " + result["status"])
    except (OSError, ValueError) as exc:
        attempts.append("HTML: " + str(exc))
    if result["status"] not in ("readable", "excluded") and browser:
        try:
            with tempfile.TemporaryDirectory() as profile:
                response = subprocess.run(
                    [browser, "--headless", "--no-first-run", "--disable-extensions",
                     f"--user-data-dir={profile}", "--virtual-time-budget=7000", "--dump-dom", url],
                    capture_output=True, timeout=20, check=True,
                )
            rendered = parse(response.stdout, competitor)
            attempts.append("Browser: " + rendered["status"])
            if rendered["status"] in ("readable", "excluded") or (
                rendered.get("word_count", 0) > result.get("word_count", 0)
            ):
                result = {"url": url, "final_url": result.get("final_url", url),
                          **rendered, "method": "browser"}
        except (OSError, subprocess.SubprocessError) as exc:
            attempts.append("Browser: " + type(exc).__name__)
    elif result["status"] not in ("readable", "excluded"):
        attempts.append("Browser unavailable")
    if "details" in result:
        base = result.get("final_url", url)
        links = result["details"].pop("links")
        sources = {}
        for link in links:
            target = urljoin(base, link["url"])
            parts = urlsplit(target)
            if parts.scheme in ("http", "https") and parts.hostname != urlsplit(base).hostname:
                sources.setdefault(target, {"url": target, "text": link["text"]})
        result["details"]["outbound_links"] = list(sources.values())
    return dict(result, attempts=attempts)


def report_page(report, label, page):
    summary = page["status"]
    if page.get("method"):
        summary += f" via {page['method']}"
    if "word_count" in page:
        summary += f", {page['word_count']} words and {len(page['sections'])} sections"
    if page.get("reason"):
        summary += f" ({page['reason']})"
    report(f"{label}: {summary}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--snapshot", type=Path)
    source.add_argument("--citations", type=Path, help="Read citations from the exact-query snapshot")
    source.add_argument("--url", help="Read one cited page without competitor filters")
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    parser.add_argument("--browser", default=shutil.which("chromium") or
                        shutil.which("google-chrome") or (str(chrome) if chrome.is_file() else None))
    parser.add_argument("--progress", action="store_true", help="Report page status to stderr")
    args = parser.parse_args()

    def report(message):
        if args.progress:
            print(message, file=sys.stderr, flush=True)

    if args.url:
        output = extract(args.url, args.browser, competitor=False)
        output["text_fragments"] = fragment_matches(args.url, output.get("sections", []))
    elif args.citations:
        output = citation_pages(json.loads(args.citations.read_text()), args.browser, report)
    else:
        snapshot = json.loads(args.snapshot.read_text())
        output = []
        readable = 0
        seen = set()
        for row in snapshot.get("competitor_candidates") or snapshot.get("organic", []):
            label = f"Rank {row.get('position', 'unknown')} · {row.get('title') or row['link']}"
            reason = exclusion(row["link"])
            if reason:
                page = {"status": "excluded", "reason": reason}
            else:
                report(f"Reading {label}")
                page = extract(row["link"], args.browser, competitor=True)
            destination = page.get("final_url", row["link"]).split("#")[0]
            if page["status"] == "readable":
                if destination in seen:
                    page = {"status": "excluded", "reason": "duplicate destination"}
                else:
                    seen.add(destination)
                    readable += 1
            report_page(report, label, page)
            output.append(dict(row, extraction=page))
            if readable == 5:
                break
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
