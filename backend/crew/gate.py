"""Deterministic gate + extraction fallbacks (eval fix, 13 Dec 2026).

The 25-case eval measured 9/25 on the live backend: the Extractor
classified every descriptive legitimate/borderline input as
`not_an_offer`, so no verdict was produced, and platform names came
back null so the EDGAR check never ran. The prompt fix in agents.py
is the first line; this module is the reliability backbone, same
pattern as last night's evidence checks: deterministic backend logic
the model cannot skip.

Rules here are deliberately narrow and quoted-evidence based:
- A text with clear investment signals is treated as an offer to
  verify even if the Extractor said otherwise. Genuinely
  non-investment text (no signals) stays `not_an_offer`.
- Name/domain/channel fallbacks only fill fields the Extractor left
  null, and only from explicit text (quoted name, "X (TICKER)",
  "X is a ... fund", a URL host, "only on WhatsApp"). Nothing is
  invented: no match means the field stays null and the check is
  reported as could-not-check.
"""
import re
from urllib.parse import urlparse

_SIGNALS = re.compile(
    r"\b(invest\w*|mutual fund|index fund|etf|adviser|advisor|"
    r"portfolio|returns?|prospectus|shareholder|fund|strategy|"
    r"trading|deposit|wallet|crypto|sec\b|fca\b|licensed|registered)\b",
    re.IGNORECASE)

_TICKER_NAME = re.compile(
    r"^\s*([A-Za-z][A-Za-z0-9&.'\- ]{2,60}?)\s*\([A-Z]{2,6}\)")
_QUOTED_NAME = re.compile(r"[“\"]([A-Z][A-Za-z0-9&.'\- ]{2,60})[”\"]")
_IS_A_NAME = re.compile(
    r"^\s*([A-Z][\w&.'\-]*(?:\s+(?:[A-Z][\w&.'\-]*|S&P|500|U\.S\.|"
    r"Core|Total|Index|Fund|ETF|Trust)){1,7})\s+is\s+(?:a|an|the)\b")
_URL = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
_CHANNEL = re.compile(
    r"\bonly on (whatsapp|telegram)\b|"
    r"\bcontact\b[^.]{0,40}\b(whatsapp|telegram)\b|"
    r"\b(whatsapp|telegram)\b[^.]{0,30}\b(only|adviser|advisor|group)\b",
    re.IGNORECASE)
# The pitch itself states no legal entity / platform identity was
# provided (borderline-02: names a strategy, "provides no legal
# entity name"). EDGAR absence for a non-entity name proves nothing:
# registration is unknown (could-not-check -> CAUTION), not an R2
# flag. R2 is for a claimed platform/adviser absent from EDGAR.
_NO_LEGAL_ENTITY = re.compile(
    r"\b(no|not|without|never)\b[^.]{0,30}"
    r"\b(legal entity|platform name|adviser name|advisor name|"
    r"company name|entity name)\b", re.IGNORECASE)


def looks_like_investment(text):
    return bool(text and _SIGNALS.search(text))


def _looks_like_name(name):
    """Proper-noun shape only. A quoted sentence ("Transfer BTC to
    our private wallet...") or a domain ("freshcapital.example")
    is not a platform name; treating it as one makes EDGAR search
    nonsense and raises a bogus R2 (measured in the v2 eval)."""
    if not name or "." in name.replace("U.S.", "").replace("S&P", ""):
        return False
    words = name.split()
    if not 1 <= len(words) <= 7:
        return False
    if words[0].lower() in ("i", "we", "you", "transfer", "send",
                             "join", "invest", "deposit", "our",
                             "the", "a", "an", "this"):
        return False
    capitalised = sum(
        1 for w in words
        if w[0].isupper() or w[0].isdigit()
        or w.lower() in ("of", "the", "and", "&"))
    return capitalised / len(words) >= 0.6


def extract_name_fallback(text):
    """Named fund/platform/strategy from explicit text, else None."""
    if not text:
        return None
    for pattern in (_TICKER_NAME, _QUOTED_NAME, _IS_A_NAME):
        m = pattern.search(text)
        if m:
            name = m.group(1).strip(" .,-")
            if _looks_like_name(name):
                return name
    return None


def extract_domain_fallback(text):
    if not text:
        return None
    m = _URL.search(text)
    if not m:
        return None
    host = urlparse(m.group(0)).hostname
    return host.lower().removeprefix("www.").rstrip(".") if host else None


def infer_contact_channel(text):
    if not text:
        return None
    m = _CHANNEL.search(text)
    if m:
        return next(g for g in m.groups() if g).lower()
    return None


def apply_gate(extracted, raw_input):
    """Return (extracted, notes). Overrides a false not_an_offer when
    the text carries investment signals; fills null name/domain/
    channel from explicit text so deterministic checks can run."""
    extracted = dict(extracted or {})
    notes = []
    if extracted.get("is_investment_offer") is None and \
            looks_like_investment(raw_input):
        # Extractor never produced output (Gemini 429/timeout before
        # it ran). Synthesise the minimal extraction from explicit
        # text only, so the deterministic checks + rules still
        # produce a degraded verdict instead of no verdict at all
        # (QA M1, 13 Dec). Fields stay null unless the fallbacks
        # below find them in the text; nothing is invented.
        extracted["is_investment_offer"] = True
        notes.append(
            "AI extraction was unavailable (rate limit), so this "
            "verdict comes from the deterministic checks and rules "
            "engine directly.")
    if extracted.get("is_investment_offer") is False and \
            looks_like_investment(raw_input):
        extracted["is_investment_offer"] = True
        notes.append(
            "Extractor said not an offer, but the text names an "
            "investment/fund/adviser, so it was verified anyway.")
    if extracted.get("is_investment_offer"):
        # Drop sentence/domain "names" from either source before
        # they reach the EDGAR check.
        for field in ("platform_name", "advisor_name"):
            if extracted.get(field) and \
                    not _looks_like_name(extracted[field]):
                extracted[field] = None
        if not extracted.get("platform_name") and \
                not extracted.get("advisor_name"):
            name = extract_name_fallback(raw_input)
            if name:
                extracted["platform_name"] = name
                notes.append(
                    f"Platform name '{name}' taken from the text "
                    "itself so the EDGAR check could run.")
        if not extracted.get("website_domain"):
            domain = extract_domain_fallback(raw_input)
            if domain:
                extracted["website_domain"] = domain
        # A name that is only the domain stem (scam-07: Extractor
        # turned freshcapital.example into "FreshCapital") was never
        # claimed as an entity in the text; EDGAR absence for it
        # proves nothing. Drop it unless the name appears in the
        # text outside the URL itself.
        domain = extracted.get("website_domain") or ""
        stem = re.sub(r"[^a-z0-9]", "", domain.split(".")[0].lower())
        text_no_urls = _URL.sub(" ", raw_input or "")
        for field in ("platform_name", "advisor_name"):
            name = extracted.get(field)
            norm = re.sub(r"[^a-z0-9]", "", (name or "").lower())
            if name and stem and \
                    (norm == stem or norm.startswith(stem)
                     or stem.startswith(norm)) and \
                    name not in text_no_urls:
                extracted[field] = None
                notes.append(
                    f"Name '{name}' came only from the domain, not "
                    "from a claimed entity, so registration stays "
                    "could-not-check rather than an R2 flag.")
        if _NO_LEGAL_ENTITY.search(raw_input or ""):
            extracted["registration_identity_unknown"] = True
            notes.append(
                "The offer provides no legal entity name, so "
                "registration is unknown (could-not-check), not "
                "an R2 flag.")
        channel = (extracted.get("contact_channel") or "").lower()
        if channel in ("whatsapp", "telegram") and \
                channel not in (raw_input or "").lower():
            # Channel must be evidenced in the text; an Extractor
            # guess ("private chat" -> whatsapp, scam-08) must not
            # raise R6.
            extracted["contact_channel"] = None
            channel = ""
        if not extracted.get("contact_channel"):
            channel = infer_contact_channel(raw_input)
            if channel:
                extracted["contact_channel"] = channel
    return extracted, notes
