"""Small helpers shared by check.py (no Ragas) and score.py (Ragas). Standard library only."""
import re

# "Good refusal" patterns for questions whose answer is NOT in the document.
_REFUSAL = re.compile(
    r"couldn'?t find|could not find|can'?t find|cannot find|unable to find|don'?t know|do not know|"
    r"not (mentioned|stated|specified|provided|available|covered|included|found)|"
    r"(isn'?t|is not|wasn'?t|was not|aren'?t|are not) (mentioned|stated|specified|provided|available|covered|included|found)|"
    r"no (relevant )?information|(doesn'?t|does not|don'?t|do not) (say|mention|contain|include|specify|have|provide)",
    re.I,
)


def abstained(answer: str) -> bool:
    return bool(_REFUSAL.search(answer))


def normalize(text: str) -> str:
    """Lowercase, drop thousands separators (11,832 -> 11832) and collapse spaces."""
    text = re.sub(r"(?<=\d),(?=\d)", "", text.lower())
    return re.sub(r"\s+", " ", text)


def _present(fact: str, haystack: str) -> bool:
    fact = normalize(fact.strip())
    if not fact:
        return True
    before = r"(?<![0-9.])" if fact[0].isdigit() else r"(?<![a-z0-9])"
    after = r"(?![0-9])" if fact[-1].isdigit() else r"(?![a-z0-9])"
    return re.search(before + re.escape(fact) + after, haystack) is not None


def facts_present(spec: str, text: str) -> bool:
    """spec = 'fact1; fact2|alternative'. Every ';' part must appear (any '|' alternative counts)."""
    hay = normalize(text)
    return all(any(_present(alt, hay) for alt in part.split("|")) for part in spec.split(";") if part.strip())
