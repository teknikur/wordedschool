#!/usr/bin/env python3
"""
Stream a Kaikki.org Wiktionary .jsonl.gz dump and extract a clean
morpheme dataset for the Worded generator.

Usage:
    python extract_morphemes.py raw-wiktextract-data.jsonl.gz -o morphemes.json
"""

import argparse
import gzip
import json
import re
from collections import Counter
from pathlib import Path

TARGET_POS = {
    "prefix",
    "suffix",
    "affix",
    "interfix",
    "combining_form",
    "root",
}

VOWELS = set("aeiouy")

# Order matters: check Greek first (many Greek forms entered via Latin/French),
# then Old English / Germanic, then Latin / French.
ORIGIN_RULES = [
    ("Greek", re.compile(r"\b(ancient greek|greek|hellenic)\b", re.I)),
    ("Old English", re.compile(r"\b(old english|proto-germanic|proto-west germanic|old norse)\b", re.I)),
    ("Latin", re.compile(r"\b(latin|old french|middle french|french|anglo-norman|romance)\b", re.I)),
]

POS_INFERENCE_RULES = [
    (re.compile(r"form(?:ing|s)? nouns? from adjectives?", re.I), ["adjective"], "noun"),
    (re.compile(r"form(?:ing|s)? nouns? from verbs?", re.I), ["verb"], "noun"),
    (re.compile(r"form(?:ing|s)? adjectives? from nouns?", re.I), ["noun"], "adjective"),
    (re.compile(r"form(?:ing|s)? adjectives? from verbs?", re.I), ["verb"], "adjective"),
    (re.compile(r"form(?:ing|s)? verbs? from (?:nouns?|adjectives?)", re.I), ["noun", "adjective"], "verb"),
    (re.compile(r"form(?:ing|s)? adverbs? from adjectives?", re.I), ["adjective"], "adverb"),
]


def detect_origin(entry: dict) -> str:
    etym = entry.get("etymology_text") or ""
    for origin, pattern in ORIGIN_RULES:
        if pattern.search(etym):
            return origin
    return "Other"


def extract_first_gloss(entry: dict) -> str:
    for sense in entry.get("senses") or []:
        glosses = sense.get("glosses") or []
        if glosses:
            return glosses[0].strip()
    return ""


def infer_pos_shift(gloss: str, pos: str) -> tuple[list[str], str | None]:
    if pos == "prefix":
        return ["any"], "same"
    for pattern, takes, outputs in POS_INFERENCE_RULES:
        if pattern.search(gloss):
            return takes, outputs
    return [], None


def normalize_type(word: str, pos: str) -> str:
    if pos in {"prefix", "suffix", "interfix", "combining_form", "root"}:
        return pos
    # Disambiguate generic "affix" using hyphen placement
    if word.startswith("-") and word.endswith("-"):
        return "interfix"
    if word.endswith("-"):
        return "prefix"
    if word.startswith("-"):
        return "suffix"
    return "affix"


def stream_kaikki(input_path: Path, include_other_origins: bool = False) -> list[dict]:
    seen = set()
    morphemes = []

    open_fn = gzip.open if input_path.suffix == ".gz" else open

    with open_fn(input_path, "rt", encoding="utf-8") as f:
        for line_num, line in enumerate(f, start=1):
            if line_num % 250_000 == 0:
                print(f"Processed {line_num:,} lines... ({len(morphemes):,} morphemes kept)")

            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            if entry.get("lang_code") != "en":
                continue

            pos = entry.get("pos")
            if pos not in TARGET_POS:
                continue

            display = (entry.get("word") or "").strip()
            clean_text = display.strip("-")
            if not clean_text or not clean_text.isalpha():
                continue

            m_type = normalize_type(display, pos)
            dedup_key = (clean_text.lower(), m_type)
            if dedup_key in seen:
                continue

            origin = detect_origin(entry)
            if not include_other_origins and origin == "Other":
                continue

            gloss = extract_first_gloss(entry)
            if not gloss:
                continue

            takes_pos, outputs_pos = infer_pos_shift(gloss, m_type)
            stratum = 2 if origin == "Old English" else 1

            seen.add(dedup_key)
            morphemes.append({
                "id": f"{m_type}_{clean_text.lower()}",
                "display": display,
                "text": clean_text.lower(),
                "type": m_type,
                "origin": origin,
                "stratum": stratum,
                "startsWithVowel": clean_text[0].lower() in VOWELS,
                "endsWithVowel": clean_text[-1].lower() in VOWELS,
                "takesPOS": takes_pos,
                "outputsPOS": outputs_pos,
                "meaning": gloss,
                "freqWeight": 10,  # Default baseline; override with MorphoLex or custom weights
            })

    return morphemes


def main():
    parser = argparse.ArgumentParser(description="Extract English morphemes from Kaikki JSONL.")
    parser.add_argument("input", type=Path, help="Path to Kaikki .jsonl or .jsonl.gz file")
    parser.add_argument("-o", "--output", type=Path, default=Path("morphemes.json"))
    parser.add_argument("--include-other", action="store_true", help="Keep morphemes with 'Other' origin")
    args = parser.parse_args()

    morphemes = stream_kaikki(args.input, include_other_origins=args.include_other)
    morphemes.sort(key=lambda m: (m["origin"], m["type"], m["text"]))

    args.output.write_text(json.dumps(morphemes, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved {len(morphemes):,} morphemes to {args.output}")
    print("By origin:", dict(Counter(m["origin"] for m in morphemes)))
    print("By type:  ", dict(Counter(m["type"] for m in morphemes)))


if __name__ == "__main__":
    main()