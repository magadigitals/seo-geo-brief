"""Check the format of a writer's brief and its separate evidence file."""
import argparse
from pathlib import Path
import re


SECTIONS = (
    "Angle and contribution",
    "Meta information",
    "Page outline",
    "Key constraints",
    "Pre-publish checks",
)
HEADING = re.compile(r"^(#{3,6}) H([123])\s*[:·.]\s*(.+)$", re.M)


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

    decisions = re.findall(r"^\s*\*\*FAQ:\s*(Yes|No)\.?\*\*", outline, re.I | re.M)
    faqs = [i for i, item in enumerate(items)
            if item[2] == "2" and re.match(r"^(?:FAQs?\b|Frequently asked questions\b)", item[3], re.I)]
    if len(decisions) != 1:
        errors.append("Record exactly one FAQ decision inside the outline.")
    elif decisions[0].lower() == "no" and faqs:
        errors.append("Move FAQ questions to relevant sections when FAQ is No.")
    elif decisions[0].lower() == "yes":
        if len(faqs) != 1:
            errors.append("Use one FAQ H2 when FAQ is Yes.")
        else:
            end = next((i for i in range(faqs[0] + 1, len(items)) if levels[i] == 2), len(items))
            questions = {item[3].strip().casefold() for item in items[faqs[0] + 1:end]
                         if item[2] == "3" and item[3].strip().endswith("?")}
            if len(questions) < 3:
                errors.append("A standalone FAQ needs at least three distinct labeled H3 questions.")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("brief", type=Path)
    parser.add_argument("evidence", type=Path)
    args = parser.parse_args()
    if args.brief.resolve() == args.evidence.resolve():
        parser.exit(1, "Provide two separate files.\n")
    try:
        errors = check(args.brief.read_text(encoding="utf-8"), args.evidence.read_text(encoding="utf-8"))
    except (OSError, UnicodeError) as exc:
        parser.exit(1, f"Could not read the files: {exc}\n")
    if errors:
        parser.exit(1, "\n".join(f"- {error}" for error in errors) + "\n")
    print("Format checks passed. Complete the editorial review before handoff.")


if __name__ == "__main__":
    main()
