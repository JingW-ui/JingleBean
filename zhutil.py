#!/usr/bin/env python3
"""Chinese subtitle typography rule for Jingle Bean:
in-line Chinese / ASCII punctuation is replaced by a space; sentence-final punctuation simply
disappears (the trailing space is trimmed); consecutive spaces collapse to one."""
import re

PUNCT = set("，。、；：！？,;:!?…—–·“”‘’\"'（）()《》〈〉【】「」『』")


def clean_zh(s: str) -> str:
    s = "".join(" " if ch in PUNCT else ch for ch in s)
    return re.sub(r"\s+", " ", s).strip()