#!/usr/bin/env python3
"""Check the Ritrovo translations against the sources.

Usage: check_strings.py [--fix-en]
- lists keys used in the sources (SwiftUI literals and loc(...)) that are
  missing from it.lproj/Localizable.strings, and keys no longer used;
- --fix-en rewrites en.lproj/Localizable.strings so it has exactly the keys
  of the Italian file, each mapped to itself.
Exit code 1 when a key is missing.
"""
import pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent / "Ritrovo"
CALLS = (r'(?:\bText|\bButton|\bLabel|\bToggle|\bSection|\.help|\bMenu|\bTextField|\bPicker|\bLink|'
         r'\bCommandMenu|\bWindow|\.accessibilityLabel|\.accessibilityValue|\.navigationTitle|\bloc)\(')
# Literals that are not interface text.
NOT_TEXT = {"", "www.cgsecurity.org"}


def strings_file(path):
    text = path.read_text(encoding="utf-8")
    pairs = re.findall(r'^"((?:[^"\\]|\\.)*)"\s*=\s*"((?:[^"\\]|\\.)*)";', text, re.M)
    unesc = lambda s: s.replace('\\"', '"').replace("\\\\", "\\")
    return {unesc(k): unesc(v) for k, v in pairs}


def interpolations_to_placeholders(text):
    """Swift \\(...) interpolations, any nesting, become %@ like the keys."""
    out, i = [], 0
    while i < len(text):
        if text.startswith("\\(", i):
            depth, i = 1, i + 2
            while i < len(text) and depth:
                depth += {"(": 1, ")": -1}.get(text[i], 0)
                i += 1
            out.append("%@")
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def literals(source):
    """String literals that follow an interface call, quotes inside
    interpolations included (they would end a naive regex)."""
    for m in re.finditer(CALLS + r"\s*\"", source):
        i, depth, buf = m.end(), 0, []
        while i < len(source):
            c = source[i]
            if c == "\\" and source.startswith("\\(", i):
                depth += 1; buf.append("\\("); i += 2; continue
            if c == "\\":
                buf.append(source[i:i + 2]); i += 2; continue
            if depth and c == "(":
                depth += 1
            elif depth and c == ")":
                depth -= 1
            elif not depth and c == '"':
                break
            buf.append(c); i += 1
        yield "".join(buf)


def used_keys():
    keys = {}
    for f in sorted((ROOT / "Sources").glob("*/*.swift")):
        if f.name == "SelfTest.swift":
            continue
        for lit in literals(f.read_text(encoding="utf-8")):
            key = interpolations_to_placeholders(lit)
            if key not in NOT_TEXT:
                keys.setdefault(key, f.name)
    return keys


def main():
    it = strings_file(ROOT / "Resources/it.lproj/Localizable.strings")
    used = used_keys()
    missing = sorted(k for k in used if k not in it)
    unused = sorted(k for k in it if k not in used and k not in NOT_TEXT)
    print(f"{len(used)} keys used, {len(it)} translated")
    for k in missing:
        print(f"MISSING ({used[k]}): {k}")
    for k in unused:
        print(f"unused: {k}")
    if "--fix-en" in sys.argv:
        esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
        head = ("/* Ritrovo interface text, English (the development language). Keys are the\n"
                "   English text used in the sources; %@ marks an inserted value. */\n\n")
        body = "".join(f'"{esc(k)}" = "{esc(k)}";\n' for k in sorted(it, key=str.lower))
        (ROOT / "Resources/en.lproj/Localizable.strings").write_text(head + body, encoding="utf-8")
        print("en.lproj rewritten")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
