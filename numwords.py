"""Spelled-out numbers back into figures (8 Dec 2026).

The Morning Outlook is written for its voice, so it says "fifty four point four percent" and "forty seven thousand
seven hundred dollars". Text that people read (the crew's posts) wants 54.4% and $47,700. figures() turns runs of
number words into figures, then "percent" into % and "dollars" into a leading $.
"""
from __future__ import annotations

import re

UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                     "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
SCALES = {"hundred": 100, "thousand": 1_000, "million": 1_000_000, "billion": 1_000_000_000, "trillion": 1_000_000_000_000}
BIG = ("million", "billion", "trillion")
WORD = "|".join(sorted([*UNITS, *TENS, *SCALES, "point", "minus", "and"], key=len, reverse=True))
RUN = re.compile(rf"\b(?:(?:{WORD})(?:[\s-]+|$))*(?:{WORD})\b", re.I)


def _value(words: list[str]) -> float | None:
    neg = False
    if words and words[0] == "minus":
        neg, words = True, words[1:]
    if "point" in words:
        i = words.index("point")
        whole, frac = words[:i], words[i + 1:]
        if not frac or any(w not in UNITS or UNITS[w] > 9 for w in frac):
            return None
        w = _value(whole) if whole else 0
        if w is None:
            return None
        v = float(f"{int(w)}." + "".join(str(UNITS[x]) for x in frac))
        return -v if neg else v
    total = current = 0
    seen = False
    for w in words:
        if w == "and":
            continue
        if w in UNITS:
            current += UNITS[w]
        elif w in TENS:
            current += TENS[w]
        elif w == "hundred":
            current = (current or 1) * 100
        elif w in SCALES:
            total += (current or 1) * SCALES[w]
            current = 0
        else:
            return None
        seen = True
    if not seen:
        return None
    v = total + current
    return -v if neg else v


def _fmt(v: float) -> str:
    if float(v).is_integer():
        v = int(v)
        return f"{v:,}" if abs(v) >= 1_000 else str(v)
    return f"{v:,}".rstrip("0").rstrip(".") if abs(v) >= 1_000 else repr(v)


HOURS = "|".join(sorted([*UNITS, "twenty one", "twenty two", "twenty three", "twenty"], key=len, reverse=True))
MINS = "hundred|o five|ten|fifteen|twenty|twenty five|thirty|thirty five|forty|forty five|fifty|fifty five"
TIME = re.compile(rf"\b({HOURS})\s+({MINS})(?=\s+(?:UTC|GMT|Bangkok|New York|London|ET)\b)", re.I)


def _time(m: re.Match) -> str:
    """'nineteen hundred UTC' → '19:00 UTC', 'thirteen thirty UTC' → '13:30 UTC'."""
    h = _value(m.group(1).lower().split())
    mins = 0 if m.group(2).lower() == "hundred" else _value(m.group(2).lower().replace("o ", "").split())
    return f"{int(h):02d}:{int(mins):02d}" if h is not None and mins is not None and h < 24 else m.group(0)


def figures(text: str) -> str:
    """'S and P five hundred fell zero point nine five percent' → 'S and P 500 fell 0.95%'."""
    def one(m: re.Match) -> str:
        raw = m.group(0)
        tail = raw[len(raw.rstrip()):]
        words = [w for w in re.split(r"[\s-]+", raw.strip().lower()) if w]
        # "37.7 million", "$48 thousand": the figure is there already and the word is its scale (29 Dec 2026: "million"
        # alone was read as 1,000,000, so people saw "37.7 $1,000,000 in liquidations")
        if words[0] in SCALES and re.search(r"\d\s*$", m.string[:m.start()]):
            return raw
        if len(words) > 2 and "point" in words and words[-1] in BIG:              # "thirty seven point seven million"
            v = _value(words[:-1])
            return raw if v is None else f"{_fmt(v)} {words[-1]}{tail}"
        while words and words[-1] in ("and", "point", "minus"):      # a word that belongs to the sentence
            words.pop()
            tail = " " + raw.strip().split()[-1] + tail
        if not words or words == ["and"]:
            return raw
        if words[0] == "and":
            return "and " + one(re.match(r".*", " ".join(raw.strip().split()[1:]) + tail))
        v = _value(words)
        unit_next = re.match(r"\s*(?:percent|per cent|dollars?)\b", m.string[m.end():], re.I)
        if v is None or (len(words) == 1 and words[0] in UNITS and UNITS[words[0]] < 10 and words[0] != "zero"
                         and not unit_next):
            return raw                                                    # "one of the", "two coins": leave words
        return _fmt(v) + tail
    out = TIME.sub(_time, text)
    out = RUN.sub(one, out)
    out = re.sub(r"(-?\d[\d,]*(?:\.\d+)?)\s*(?:percent|per cent)\b", r"\1%", out, flags=re.I)
    out = re.sub(r"(?<![\d$.,])(-?)(\d[\d,]*(?:\.\d+)?)\s+(thousand|million|billion|trillion)\s+dollars?\b", r"\1$\2 \3", out, flags=re.I)
    out = re.sub(r"(-?\d[\d,]*(?:\.\d+)?)\s*dollars?\b", lambda m: ("-$" + m.group(1)[1:]) if m.group(1).startswith("-") else "$" + m.group(1), out, flags=re.I)
    out = re.sub(r"\bS and P\b", "S&P", out)
    return out
