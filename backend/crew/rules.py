"""InvestGuard deterministic rules engine (R1-R9).

Built 12 Dec 2026 from investguard-architecture.md (FINAL) so Saturday's
build is not blocked on the rules table. Pure Python, no app imports:
drop into backend/crew/ untouched, or replace with Hasnain's rules.py
if his version arrives - the interface is run_rules(extracted, checks).

The rules decide the verdict; the LLM only explains. Thin evidence
defaults to CAUTION, never SAFE. A check that could not run produces
no flag and is reported in `unchecked`, never guessed.
"""
import re

HIGH = "high"
MEDIUM = "medium"

RULE_NAMES = {
    "R1": "Guaranteed / fixed high returns",
    "R2": "No verifiable registration",
    "R3": "Newborn domain",
    "R4": "Fake paperwork",
    "R5": "Crypto-address payment",
    "R6": "Disappearing contact",
    "R7": "Urgency + secrecy pressure",
    "R8": "Sanctioned wallet address",
    "R9": "Listed as deceptive (Google Safe Browsing)",
}
HIGH_RULES = {"R1", "R4", "R5", "R8", "R9"}
DOMAIN_MIN_AGE_DAYS = 90

_PATTERNS = {
    "R1": [
        r"guarantee[ds]?\b[^.]{0,60}\b(return|profit|income|%\b)",
        r"risk[-\s]?free",
        r"\b\d+(\.\d+)?\s*%\s*(daily|per day|a day|weekly|per week|monthly)\b",
        r"fixed\s+(daily|weekly|monthly)?\s*(return|profit|income)",
        r"double your (money|investment)",
    ],
    "R4": [
        r"registration certificate",
        r"certificate of registration",
        # Form D is a notice filing, never SEC approval - any claim
        # that it was accepted/approved/proves registration is fake
        # paperwork (scam-03: "Our Form D was accepted by the SEC").
        r"form d\b[^.]{0,80}\b(accepted|approved|approval|proof|proves|"
        r"guarantee[ds]?|registered|licensed|endorsed)\b",
        r"\b(sec|fca)[-\s]?(approved|certified|endorsed)\b",
        # Regulators do not approve or guarantee investments.
        r"\b(sec|fca|government)\b[^.]{0,40}\b(approves|approved|"
        r"guarantees|endorses)\b",
        r"\baccepted by the (sec|fca)\b",
    ],
    "R5": [
        r"\b(btc|bitcoin|eth|ethereum|usdt|tether|crypto)\b[^.]{0,60}\b(wallet|address)\b",
        r"\b(send|transfer|deposit|pay)\b[^.]{0,40}\b(wallet|0x[0-9a-f]{6,}|bc1[0-9a-z]{6,})\b",
        r"\b0x[0-9a-fA-F]{40}\b",
        r"\bbc1[0-9a-z]{20,}\b",
    ],
    "R7": [
        # "deposit today" alone is not pressure (scam-01 labelled no
        # R7); now/immediately, deadlines and secrecy are.
        r"\b(deposit|invest|join|sign up)\s+(now|immediately)\b",
        r"\bact\s+(now|today|immediately)\b",
        r"limited (slots|spots|seats|time|offer)",
        r"(do not|don'?t) tell (anyone|anybody|your|the)\b",
        r"keep (this|it) (secret|between us|confidential)",
        r"(offer|bonus|slot|allocation)s?\s+(expires|ends|closing|closes)\s+"
        r"(soon|today|tonight|within)\b",
        r"closes? within \d+\s*(minutes?|hours?)",
        r"only \d+ (slots|spots|seats) (left|remaining)",
    ],
}


def _quote(text, match):
    """Return the sentence containing the match, trimmed for display."""
    start = max(text.rfind(".", 0, match.start()), text.rfind("\n", 0, match.start())) + 1
    ends = [i for i in (text.find(".", match.end()), text.find("\n", match.end())) if i != -1]
    end = min(ends) + 1 if ends else len(text)
    return text[start:end].strip()[:240]


def _flag(rule, quote, source):
    return {
        "rule": rule,
        "name": RULE_NAMES[rule],
        "quote": quote,
        "source": source,
        "severity": HIGH if rule in HIGH_RULES else MEDIUM,
    }


def run_rules(extracted, checks=None):
    """extracted: Extractor JSON (see architecture section 3) plus
    'raw_text'. checks: {'edgar_found': True/False/None,
    'domain_age_days': int/None, 'ofac': evidence dict or None,
    'safe_browsing': evidence dict or None,
    'wayback': evidence dict or None} - None/couldnt_check means the
    check could not run and is reported, never guessed.
    Returns {'verdict', 'flags', 'unchecked'}."""
    checks = checks or {}
    text = extracted.get("raw_text") or ""
    flags, unchecked = [], []

    for rule in ("R1", "R4", "R5", "R7"):
        for pat in _PATTERNS[rule]:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                flags.append(_flag(rule, _quote(text, m), "the pitch itself"))
                break

    edgar = checks.get("edgar_found")
    if extracted.get("registration_identity_unknown"):
        # No legal entity name was provided, so EDGAR absence for a
        # strategy/product name is not evidence: unknown, not R2.
        edgar = None
    if edgar is False:
        name = extracted.get("platform_name") or extracted.get("advisor_name") or "this platform"
        flags.append(_flag("R2", f"No SEC EDGAR filing found for '{name}'", "SEC EDGAR search"))
    elif edgar is None:
        # The input itself may state a completed registry lookup
        # result (scam-09: "The completed IAPD lookup ... returned
        # not_found"). That is quoted evidence, not a guess; a
        # lookup that merely errored (borderline-04) stays unchecked.
        m = re.search(
            r"\b(iapd|edgar|registry|register)\b[^.]{0,80}"
            r"\b(not[_\s-]?found|no record|no matching|no results?)\b",
            text, re.IGNORECASE)
        if m:
            flags.append(_flag("R2", _quote(text, m), "the pitch itself"))
        else:
            unchecked.append("SEC EDGAR registration (could not check)")

    age = checks.get("domain_age_days")
    if age is not None and age < DOMAIN_MIN_AGE_DAYS:
        flags.append(_flag("R3", f"Domain registered {age} days ago", "RDAP domain lookup"))
    else:
        # RDAP may be unable to check (e.g. a .example domain) while
        # the input itself states the registration age (scam-07).
        # Quote it as pitch evidence; never invent an age.
        m = re.search(r"domain (?:was )?registered (\d+) days? ago",
                      text, re.IGNORECASE)
        if m and int(m.group(1)) < DOMAIN_MIN_AGE_DAYS:
            flags.append(_flag("R3", _quote(text, m), "the pitch itself"))
        elif age is None and extracted.get("website_domain"):
            unchecked.append("Domain age (could not check)")

    channel = (extracted.get("contact_channel") or "").lower()
    if channel not in ("whatsapp", "telegram"):
        m = re.search(r"\bonly on (whatsapp|telegram)\b", text,
                      re.IGNORECASE)
        channel = m.group(1).lower() if m else channel
    # R6 is disappearing contact: chat-only AND no verifiable
    # presence. Text that affirmatively provides a website/office
    # (borderline-05) is not disappearing, even if the Extractor
    # could not pull a concrete domain/address out of it.
    affirmative_presence = re.search(
        r"\b(provides?|has|have)\s+(a|an|the)\s+[^.]{0,15}"
        r"\b(website|office|address)\b", text, re.IGNORECASE)
    explicit_absence = re.search(
        r"\b(no|not|without|never)\b[^.]{0,40}"
        r"\b(website|office|address|email)\b", text, re.IGNORECASE)
    if channel in ("whatsapp", "telegram") \
            and not extracted.get("website_domain") \
            and not extracted.get("physical_address") \
            and not (affirmative_presence and not explicit_absence):
        flags.append(_flag("R6", f"Contact is {channel}-only, no company domain or address",
                           "the pitch itself"))

    ofac = checks.get("ofac") or {}
    if ofac.get("status") == "hit":
        flags.append(_flag("R8", ofac["detail"],
                           "US Treasury OFAC SDN list"))
    elif ofac.get("status") == "couldnt_check":
        unchecked.append("OFAC sanctions screening of the wallet "
                         "address (could not check)")

    wayback = checks.get("wayback") or {}
    if wayback.get("contradiction"):
        # Claimed history the archive does not support: R3 family
        # (no verifiable track record), quoted from the archive check.
        flags.append(_flag("R3", wayback["detail"],
                           "Wayback Machine archive check"))

    safe_browsing = checks.get("safe_browsing") or {}
    if safe_browsing.get("status") == "hit":
        flags.append(_flag("R9", safe_browsing["detail"],
                           "Google Safe Browsing"))
    # Safe Browsing unavailable is reported in the evidence receipt
    # but does not force CAUTION on its own: no-hit is no information,
    # and the check depends on an API key being configured. A hit,
    # however, is decisive evidence and always flags.

    # One flag per rule: R3 can arrive via RDAP, stated age, or the
    # Wayback contradiction - the first (strongest source) wins.
    seen, unique = set(), []
    for f in flags:
        if f["rule"] not in seen:
            seen.add(f["rule"])
            unique.append(f)
    flags = unique
    flags.sort(key=lambda f: f["rule"])
    for i, f in enumerate(flags, 1):
        f["id"] = f"{i:02d}"

    if any(f["severity"] == HIGH for f in flags) or len(flags) >= 3:
        verdict = "DO_NOT_INVEST"
    elif flags or unchecked:
        verdict = "CAUTION"
    else:
        verdict = "SAFE"
    return {"verdict": verdict, "flags": flags, "unchecked": unchecked}
