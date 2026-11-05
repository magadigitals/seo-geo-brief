"""Check the format of a writer's brief and its separate evidence file."""
import argparse
import hashlib
import json
import sys
from pathlib import Path
import re


SECTIONS = (
    "Angle and contribution",
    "Meta information",
    "Page outline",
    "Key constraints",
    "Pre-publish checks",
)
HEADING = re.compile(r"^(#{3,6}) H([123])\s*[:·.–—-]\s*(.+)$", re.M)


def check(brief, evidence):
    errors = []
    if not evidence.strip():
        errors.append("Provide a separate, nonempty evidence file.")
    if brief.strip() == evidence.strip():
        errors.append("The brief and evidence file contain the same text.")
    headings = list(re.finditer(r"^## (.+)$", brief, re.M))
    expected = [f"{i}. {name}" for i, name in enumerate(SECTIONS, 1)]
    if [match[1] for match in headings] != expected:
        errors.append("Use the five writer sections in template order. Put research in the evidence file.")
    if re.search(r"^#{1,6}\s+(?:Appendix\b|Evidence\b|Research\b|Search-demand map\b|AI Overview findings\b)", brief, re.I | re.M):
        errors.append("Move research headings and their content to the evidence file.")
    if re.search(r"https?://|\]\[|^\s*\[[^\]]+\]:\s*\S|\]\([^)]*\)", brief, re.I | re.M):
        errors.append("Remove links and reference citations from the writer's brief.")
    if re.search(r"\[(?:[ACGNQRS]\d+)(?:[\s,–—-]+[ACGNQRS]\d+)*\]", brief):
        errors.append("Remove evidence codes from the writer's brief.")
    meta = re.findall(r"^\s*(?:-\s+)?\*\*Meta description\*\*\s*[:·]\s*(.+)$", brief, re.M)
    if len(meta) != 1 or not 150 <= len(meta[0].strip()) <= 160:
        errors.append("Give one meta description of 150–160 characters.")

    outline_match = re.search(r"^## 3\. Page outline\s*\n(.*?)(?=^## |\Z)", brief, re.M | re.S)
    outline = outline_match[1] if outline_match else ""
    items = list(HEADING.finditer(outline))
    levels = [int(item[2]) for item in items]
    if not levels or levels[0] != 1 or levels.count(1) != 1 or 2 not in levels:
        errors.append("Start the outline with one labeled H1 and at least one labeled H2.")
    for index, item in enumerate(items):
        level = levels[index]
        if len(item[1]) != level + 2 or (level == 3 and 2 not in levels[:index]):
            errors.append(f"Fix the nesting for H{level} {item[3]}.")
    if len(re.findall(r"^#{3,6}\s+", outline, re.M)) != len(items):
        errors.append("Label each heading inside the outline as H1, H2 or H3.")

    faqs = [i for i, item in enumerate(items)
            if item[2] == "2" and re.match(r"^(?:FAQs?\b|Frequently asked questions\b)", item[3], re.I)]
    if len(faqs) != 1:
        errors.append("Include exactly one FAQ H2.")
    else:
        start = faqs[0] + 1
        end = next((i for i in range(start, len(items)) if levels[i] == 2), len(items))
        if end != len(items):
            errors.append("Place the FAQ after the main outline sections.")
        questions = [item[3].strip().casefold() for item in items[start:end]]
        if not 3 <= len(questions) <= 5 or len(set(questions)) != len(questions) or any(
            not question.endswith("?") for question in questions
        ):
            errors.append("The FAQ needs three to five distinct labeled H3 questions.")
        for i in range(start, end):
            next_heading = items[i + 1].start() if i + 1 < len(items) else len(outline)
            if not outline[items[i].end():next_heading].strip():
                errors.append(f"Write a direct answer under {items[i][3]}.")
    return errors


REVIEW_CHECKS = (
    "Early answer", "Complete intent", "Competitive advantage", "AI Overview use",
    "Concrete deliverables", "Metadata and H1", "Questions and FAQ",
    "Plain language", "Separate files",
)


def review_errors(brief, evidence, extraction=None):
    review = re.search(r"^## Final review\s*\n(.*?)(?=^## |\Z)", evidence, re.M | re.S)
    if not review:
        return ["Add a Final review section to the evidence file."]
    body = review[1]
    errors = []
    digest = hashlib.sha256(brief.encode("utf-8")).hexdigest()
    if re.findall(r"^<!-- Brief fingerprint: ([a-f0-9]{64}) -->$", body, re.M) != [digest]:
        errors.append("The review fingerprint is missing or stale. Review the current brief and record its fingerprint.")
    counts = {}
    for label in ("Ranked pages read", "Supplemental pages read", "Overview claims reviewed",
                  "Overview claims verified"):
        values = re.findall(rf"^- {label}: (\d+)\s*$", body, re.M)
        if len(values) != 1:
            errors.append(f"Record one count for {label.lower()}.")
        else:
            counts[label] = int(values[0])
    if extraction is not None and "Ranked pages read" in counts:
        readable = {row["position"] for row in extraction
                    if row.get("position") is not None
                    and row.get("extraction", {}).get("status") == "readable"}
        recovered = re.findall(r"^- Ranked page recovered: (\d+) — (https?://\S+)$", body, re.M)
        available = readable | {int(rank) for rank, _ in recovered}
        if counts["Ranked pages read"] > len(available):
            errors.append("The ranked page count exceeds the readable extraction results and documented recoveries.")
    reviewed = counts.get("Overview claims reviewed")
    verified = counts.get("Overview claims verified")
    if reviewed is not None and verified is not None and verified > reviewed:
        errors.append("Verified overview claims cannot exceed reviewed claims.")
    for name in REVIEW_CHECKS:
        rows = re.findall(
            rf"^### {name} — (Pass with limits|Pass|Fix)\s*\n(.*?)(?=^### |\Z)",
            body, re.M | re.S,
        )
        if len(rows) != 1:
            errors.append(f"Record one review verdict for {name}.")
            continue
        verdict, notes = rows[0]
        quotes = re.findall(r"^> (.+)$", notes, re.M)
        if not any(quote.strip() and quote.strip() in brief for quote in quotes):
            errors.append(f"Quote exact brief wording for {name}.")
        if not re.search(r"^Why: \S", notes, re.M):
            errors.append(f"Explain the verdict for {name}.")
        if verdict == "Fix":
            errors.append(f"Repair and re-review {name}.")
        if verdict == "Pass with limits" and not re.search(r"^Limit: \S", notes, re.M):
            errors.append(f"State the limit for {name}.")
        if name == "Competitive advantage" and counts.get("Ranked pages read", 5) < 5 and verdict == "Pass":
            errors.append("Use Pass with limits for a comparison with fewer than five ranked pages.")
        if name == "AI Overview use" and reviewed is not None and verified is not None and verified < reviewed and verdict == "Pass":
            errors.append("Use Pass with limits when some overview claims lack verified support.")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--extraction", type=Path, help="Saved ranked extraction JSON")
    parser.add_argument("--fingerprint", action="store_true", help="Print the current brief fingerprint")
    args = parser.parse_args()
    if args.brief.resolve() == args.evidence.resolve():
        parser.exit(1, "Provide two separate files.\n")
    try:
        brief = args.brief.read_text(encoding="utf-8")
        if args.fingerprint:
            print(hashlib.sha256(brief.encode("utf-8")).hexdigest())
            return
        extraction = json.loads(args.extraction.read_text(encoding="utf-8")) if args.extraction else None
        evidence = args.evidence.read_text(encoding="utf-8")
        errors = check(brief, evidence) + review_errors(brief, evidence, extraction)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Could not read the files: {exc}\n")
    if errors:
        parser.exit(1, "\n".join(f"- {error}" for error in errors) + "\n")
    for label, document in (("Brief", brief), ("Evidence", evidence)):
        sentences = (part for line in document.splitlines()
                     if line and not line.startswith(("#", "|", "<!--"))
                     for part in re.split(r"(?<=[.!?])\s+", line))
        long = sum(len(re.findall(r"\b[\w’'-]+\b", sentence)) > 20 for sentence in sentences)
        if long:
            print(f"{label}: {long} sentence-like lines or sentences over 20 words. Review for clarity.",
                  file=sys.stderr)
    print("Format and review record checks passed.")


if __name__ == "__main__":
    main()
