import re

FORM_TOKENS = [
    "tablet",
    "capsule",
    "syrup",
    "injection",
    "drop",
    "drops",
    "cream",
    "ointment",
    "gel",
    "suspension",
    "inhaler",
    "powder",
]

_FORM_ALIAS_PATTERNS: list[tuple[str, str]] = [
    (r"\b(?:eye\s+drops?|ear\s+drops?|nasal\s+drops?|drops?)\.?\b", "drops"),
    (r"\b(?:dry\s+syrup|susp(?:ension)?)\.?\b", "suspension"),
    (r"\b(?:syp|syrup|elixir|lincus)\.?\b", "syrup"),
    (r"\b(?:tab(?:let)?s?|dt)\.?\b", "tablet"),
    (r"\b(?:cap(?:sule)?s?|rotacaps?)\.?\b", "capsule"),
    (r"\b(?:inj(?:ection)?|vial|amp(?:oule)?|pen)\.?\b", "injection"),
    (r"\b(?:inh(?:aler)?|respules?|mdi)\.?\b", "inhaler"),
    (r"\b(?:oint(?:ment)?)\.?\b", "ointment"),
    (r"\b(?:crm|cream)\.?\b", "cream"),
    (r"\b(?:gel)\.?\b", "gel"),
    (r"\b(?:sachets?|powder|granules)\.?\b", "powder"),
]

_STRIP_FORM_RE = re.compile(
    r"\b(?:tablets?|tabs?|tab|capsules?|caps?|cap|rotacaps?|syrups?|syp|elixir|lincus|"
    r"suspensions?|susp|injections?|inj|vials?|ampoules?|amp|pens?|inhalers?|inh|respules?|mdi|"
    r"drops?|ointments?|oint|creams?|crm|gels?|sachets?|powder|granules|dt)\b\.?",
    re.IGNORECASE,
)

_PACK_TOKEN_RE = re.compile(
    r"\(\s*\d+\s*['`’]?s\s*\)|\b\d+\s*['`’]?s\b|\b(?:strip|strips|bottle|btl|pack|pk|box)\b",
    re.IGNORECASE,
)

_COMPOUND_STRENGTH_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:mg|mcg|iu|ml|g|%)?\s*/\s*(\d+(?:\.\d+)?)\s*(mg|mcg|iu/ml|iu|ml|g|%)",
    re.IGNORECASE,
)
_SINGLE_STRENGTH_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(iu/ml|mg|mcg|iu|ml|g|%)\b",
    re.IGNORECASE,
)


def normalize_text(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9\s\+\-/\.'`’]", " ", s)
    s = re.sub(
        r"\b(\d+(?:\.\d+)?\s*(?:/\s*\d+(?:\.\d+)?\s*)?(?:iu/ml|mg|ml|mcg|g|iu|%))\b",
        " ",
        s,
    )
    s = _STRIP_FORM_RE.sub(" ", s)
    s = _PACK_TOKEN_RE.sub(" ", s)
    s = s.replace("'", " ").replace("`", " ").replace("’", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def normalize_salt(s: str) -> str:
    parts = re.split(r"\+|/|,| and ", s.lower())
    parts = [re.sub(r"[^a-z0-9 ]", " ", p).strip() for p in parts]
    parts = [re.sub(r"\s+", " ", p) for p in parts if p]
    return "+".join(sorted(set(parts)))


def extract_strength(s: str) -> str | None:
    if not s:
        return None
    m_comp = _COMPOUND_STRENGTH_RE.search(s)
    if m_comp:
        return f"{m_comp.group(1)}/{m_comp.group(2)} {m_comp.group(3).lower()}"
    m_single = _SINGLE_STRENGTH_RE.search(s)
    if m_single:
        return f"{m_single.group(1)} {m_single.group(2).lower()}"
    return None


def extract_form(s: str) -> str | None:
    if not s:
        return None
    low = s.lower()
    for pattern, canonical_form in _FORM_ALIAS_PATTERNS:
        if re.search(pattern, low):
            return canonical_form
    return None


def canonical_key(salt: str, strength: str, form: str) -> str:
    return f"{normalize_salt(salt)}|{strength.lower().strip()}|{form.lower().strip()}"
