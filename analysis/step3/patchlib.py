"""Exact-match patch helpers for the JAIR revision. Each rep() asserts one match."""
import re

FAILS = []


def rep(text, old, new, label=""):
    n = text.count(old)
    if n != 1:
        FAILS.append(f"{label}: expected 1 match, found {n}: {old[:70]!r}")
        return text
    return text.replace(old, new)


def rep_between(text, start, end, new, label="", include_end=False):
    i = text.find(start)
    if i < 0:
        FAILS.append(f"{label}: start not found: {start[:70]!r}")
        return text
    j = text.find(end, i + len(start))
    if j < 0:
        FAILS.append(f"{label}: end not found: {end[:70]!r}")
        return text
    if include_end:
        j += len(end)
    return text[:i] + new + text[j:]


def rep_regex(text, pattern, new, label="", flags=re.S):
    m = list(re.finditer(pattern, text, flags))
    if len(m) != 1:
        FAILS.append(f"{label}: regex matched {len(m)} times")
        return text
    return text[:m[0].start()] + new + text[m[0].end():]
