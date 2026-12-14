"""Banglish (bn-mix) quality gates — mirrors scripts/check_banglish.py."""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
I18N_DIR = os.path.join(ROOT, "frontend", "assets", "i18n")
BENGALI = re.compile(r"[\u0980-\u09FF]")
PLACEHOLDER = re.compile(r"\{[a-zA-Z_]+\}")

BANNED = [
    "ওয়েবসাইট", "ড্যাশবোর্ড", "পাবলিশ", "টেমপ্লেট", "লগইন", "ইনভয়েস",
    "সাবডোমেইন", "ড্রাফট", "প্ল্যান", "সাইট", "টিকেট", "মিডিয়া", "সাপোর্ট",
    "পেমেন্ট", "ইমেইল", "ডোমেইন", "অ্যাকাউন্ট", "বিলিং",
]
ALLOWLIST_KEYS = {"_meta.style"}


def flatten(data, prefix=""):
    out = {}
    for k, v in data.items():
        if isinstance(v, dict):
            out.update(flatten(v, prefix + k + "."))
        else:
            out[prefix + k] = v
    return out


def load(name):
    with open(os.path.join(I18N_DIR, name), encoding="utf-8") as f:
        return flatten(json.load(f))


EN = load("en.json")
BN = load("bn-mix.json")


def test_key_parity():
    assert set(EN) == set(BN), sorted(set(EN) ^ set(BN))


def test_long_strings_have_bengali_script():
    for key, value in BN.items():
        if key in ALLOWLIST_KEYS or not isinstance(value, str):
            continue
        if len(value.split()) > 3:
            assert BENGALI.search(value), f"{key}: {value!r}"


def test_no_pure_english_leak():
    for key, value in BN.items():
        if key in ALLOWLIST_KEYS or not isinstance(value, str):
            continue
        if len(value.split()) >= 4:
            assert BENGALI.search(value), f"{key}: {value!r}"


def test_no_banned_transliterations():
    for key, value in BN.items():
        if not isinstance(value, str):
            continue
        for banned in BANNED:
            assert banned not in value, f"{key} contains {banned!r}: {value!r}"


def test_spelling_consistency():
    all_bn = "\n".join(str(v) for v in BN.values())
    assert "Signup" not in all_bn
    assert "Sign up" in all_bn
    assert "Log in" not in all_bn
    assert "Bkash" not in all_bn


def test_style_no_tumi_no_mixed_fullstop():
    for key, value in BN.items():
        if not isinstance(value, str):
            continue
        assert "তুমি" not in value and "তোমার" not in value, key
        for sentence in re.split(r"(?<=[.!?।])\s+", value):
            assert not ("." in sentence and "।" in sentence), f"{key}: {sentence!r}"


def test_placeholder_integrity():
    for key in EN:
        assert sorted(PLACEHOLDER.findall(str(EN[key]))) == sorted(PLACEHOLDER.findall(str(BN.get(key, "")))), key


def test_html_i18n_keys_exist_in_both():
    used = set()
    for dirpath, _dirs, files in os.walk(os.path.join(ROOT, "frontend")):
        for name in files:
            if name.endswith(".html"):
                used.update(re.findall(r'data-i18n(?:-[a-z-]+)?="([^"]+)"',
                                       open(os.path.join(dirpath, name), encoding="utf-8").read()))
    for key in used:
        assert key in EN, f"missing in en.json: {key}"
        assert key in BN, f"missing in bn-mix.json: {key}"
