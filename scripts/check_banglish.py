#!/usr/bin/env python
"""Banglish (bn-mix) quality gates. Exit 1 on any failure.

Checks: key parity en/bn-mix, Bengali-script presence in long bn-mix
strings, no pure-English leaks, no banned transliterations of glossary
terms, no তুমি/তোমার, no mixed ./। in one sentence, placeholder parity,
and that every data-i18n* key used in HTML exists in both dictionaries.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N_DIR = ROOT / "frontend" / "assets" / "i18n"
BENGALI = re.compile(r"[\u0980-\u09FF]")
PLACEHOLDER = re.compile(r"\{[a-zA-Z_]+\}")

# Bengali transliterations of English-keep glossary terms: never allowed.
BANNED = [
    "ওয়েবসাইট", "ড্যাশবোর্ড", "পাবলিশ", "টেমপ্লেট", "লগইন", "ইনভয়েস",
    "সাবডোমেইন", "ড্রাফট", "প্ল্যান", "সাইট", "টিকেট", "মিডিয়া", "সাপোর্ট",
    "পেমেন্ট", "ইমেইল", "ডোমেইন", "অ্যাকাউন্ট", "বিলিং",
    # Wave 2 (Section 7 keep-in-English additions): Analytics, Notification,
    # Version, Preview, Export, Session and friends stay in English.
    "অ্যানালিটিক্স", "নোটিফিকেশন", "ভার্সন", "প্রিভিউ", "এক্সপোর্ট", "সেশন",
]
# (canonical, forbidden variant) spelling-consistency pairs.
VARIANTS = [("Sign up", "Signup"), ("Login", "Log in"), ("bKash", "Bkash")]
# Values allowed to be pure English (brand / plan names / URLs only).
ALLOWLIST_KEYS = {"_meta.style"}


def flatten(data, prefix=""):
    out = {}
    for key, value in data.items():
        full = f"{prefix}{key}"
        if isinstance(value, dict):
            out.update(flatten(value, full + "."))
        else:
            out[full] = value
    return out


def load(name):
    return flatten(json.loads((I18N_DIR / name).read_text(encoding="utf-8")))


def check():
    failures = []
    en = load("en.json")
    bn = load("bn-mix.json")

    if set(en) != set(bn):
        failures.append(f"key parity: missing in bn-mix={sorted(set(en)-set(bn))} extra={sorted(set(bn)-set(en))}")

    all_bn_text = "\n".join(str(v) for v in bn.values())
    for key, value in bn.items():
        if not isinstance(value, str):
            continue
        words = value.split()
        if key not in ALLOWLIST_KEYS and len(words) > 3 and not BENGALI.search(value):
            failures.append(f"pure-English leak [{key}]: {value!r}")
        if key not in ALLOWLIST_KEYS and len(words) >= 4 and not BENGALI.search(value):
            failures.append(f"script check [{key}]: {value!r}")
        for banned in BANNED:
            if banned in value:
                failures.append(f"banned transliteration [{key}] {banned!r}: {value!r}")
        if "তুমি" in value or "তোমার" in value:
            failures.append(f"style তুমি/তোমার [{key}]: {value!r}")
        for sentence in re.split(r"(?<=[.!?।])\s+", value):
            if "." in sentence and "।" in sentence:
                failures.append(f"mixed ./। [{key}]: {value!r}")
        if key in en and isinstance(en[key], str):
            if sorted(PLACEHOLDER.findall(en[key])) != sorted(PLACEHOLDER.findall(value)):
                failures.append(f"placeholder parity [{key}]: en={en[key]!r} bn={value!r}")

    for canon, variant in VARIANTS:
        if canon in all_bn_text and re.search(rf"\b{re.escape(variant)}\b", all_bn_text):
            failures.append(f"spelling inconsistency: {variant!r} used alongside {canon!r}")

    html_files = list(ROOT.glob("frontend/**/*.html"))
    used = set()
    for path in html_files:
        for m in re.finditer(r'data-i18n(?:-[a-z-]+)?="([^"]+)"', path.read_text(encoding="utf-8")):
            used.add(m.group(1))
    for key in sorted(used):
        if key not in en:
            failures.append(f"data-i18n key missing in en.json: {key}")
        if key not in bn:
            failures.append(f"data-i18n key missing in bn-mix.json: {key}")
    return failures


def main():
    failures = check()
    if failures:
        print(f"BANGLISH CHECK FAILED ({len(failures)}):")
        for f in failures:
            print(" -", f)
        return 1
    print("Banglish check passed: parity, script, glossary, style, placeholders, data-i18n keys.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
