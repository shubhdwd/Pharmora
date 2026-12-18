
import re

FORM_TOKENS = ["tablet","capsule","syrup","injection","drop","drops","cream","ointment","gel","suspension","inhaler","powder"]

def normalize_text(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s\+\-/\.]", " ", s)
    s = re.sub(r"\b(\d+\s?(mg|ml|mcg|g|iu|%))\b", " ", s)
    s = re.sub(r"\b(" + "|".join(FORM_TOKENS) + r")s?\b", " ", s)
    s = re.sub(r"\b(strip|strips|tab|tabs|cap|caps|bottle|pack)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def normalize_salt(s: str) -> str:
    parts = re.split(r"\+|/|,| and ", s.lower())
    parts = [re.sub(r"[^a-z0-9 ]", " ", p).strip() for p in parts]
    parts = [re.sub(r"\s+", " ", p) for p in parts if p]
    return "+".join(sorted(set(parts)))

def extract_strength(s: str) -> str | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s?(mg|ml|mcg|g|iu|%)", s.lower())
    if not m:
        return None
    return f"{m.group(1)} {m.group(2)}"

def extract_form(s: str) -> str | None:
    s = s.lower()
    for t in FORM_TOKENS:
        if re.search(rf"\b{t}s?\b", s):
            return t
    return None

def canonical_key(salt: str, strength: str, form: str) -> str:
    return f"{normalize_salt(salt)}|{strength.lower().strip()}|{form.lower().strip()}"
