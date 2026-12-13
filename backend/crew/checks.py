"""InvestGuard deterministic evidence checks (added 13 Dec 2026).

Real checks only, same honesty contract as crew/tools.py: a check
that cannot run reports status 'couldnt_check', never a pass; absence
of evidence is stated as absence, never as safety. No mock data.

Feature 1: return-maths reality check - pure computation on the
return rate the pitch itself claims. If no rate is claimed, nothing
is shown; a rate is never invented or guessed.
"""
import io
import json
import math
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree

_PERIODS = {
    "day": ("daily", 365),
    "daily": ("daily", 365),
    "week": ("weekly", 52),
    "weekly": ("weekly", 52),
    "month": ("monthly", 12),
    "monthly": ("monthly", 12),
    "quarter": ("quarterly", 4),
    "quarterly": ("quarterly", 4),
    "year": ("annual", 1),
    "yearly": ("annual", 1),
    "annual": ("annual", 1),
    "annually": ("annual", 1),
    "annum": ("annual", 1),
}

_RATE_RE = re.compile(
    r"(?P<rate>\d+(?:\.\d+)?)\s*(?:%|percent|per\s*cent)\s*"
    r"(?:/|per\s+|a\s+|each\s+|every\s+)?"
    r"(?P<period>day|daily|week|weekly|month|monthly|quarter|quarterly|"
    r"year|yearly|annual|annually|annum)\b",
    re.IGNORECASE)
_RATE_RE2 = re.compile(
    r"(?P<period>daily|weekly|monthly|quarterly|annual|yearly)\s+"
    r"(?:returns?|profits?|income|yield|gains?|interest)\s+"
    r"(?:of\s+|up\s+to\s+|:)?\s*(?P<rate>\d+(?:\.\d+)?)\s*(?:%|percent)",
    re.IGNORECASE)
_DOUBLE_RE = re.compile(
    r"double\s+(?:your\s+)?(?:money|investment|deposit|capital)\s+"
    r"in\s+(?P<n>\d+)\s*(?P<unit>days?|weeks?|months?)",
    re.IGNORECASE)
_FEE_WORDS = ("fee", "charge", "commission", "cost", "expense",
              "withdrawal fee", "spread")


def _sentence(text, start, end):
    s = max(text.rfind(".", 0, start), text.rfind("\n", 0, start)) + 1
    ends = [i for i in (text.find(".", end), text.find("\n", end)) if i != -1]
    e = min(ends) + 1 if ends else len(text)
    return text[s:e].strip()[:240]


def format_money(value):
    """Sensible display for compounded amounts, however absurd."""
    if value < 1_000_000:
        return f"${value:,.0f}"
    for limit, name in ((1e9, "million"), (1e12, "billion"),
                        (1e15, "trillion"), (1e18, "quadrillion")):
        if value < limit:
            return f"${value / (limit / 1000):,.1f} {name}"
    exponent = math.floor(math.log10(value))
    mantissa = value / 10 ** exponent
    return f"${mantissa:.1f} × 10^{exponent}"


def _candidates(text):
    found = []
    for pattern in (_RATE_RE, _RATE_RE2):
        for m in pattern.finditer(text):
            quote = _sentence(text, m.start(), m.end())
            if any(w in quote.lower() for w in _FEE_WORDS):
                continue  # a fee percentage is not a promised return
            rate = float(m.group("rate"))
            if rate <= 0:
                continue
            period, per_year = _PERIODS[m.group("period").lower()]
            found.append({"rate_pct": rate, "period": period,
                          "per_year": per_year, "quote": quote})
    for m in _DOUBLE_RE.finditer(text):
        n, unit = int(m.group("n")), m.group("unit").lower()
        days = n * {"day": 1, "days": 1, "week": 7, "weeks": 7,
                    "month": 30, "months": 30}[unit]
        if days <= 0:
            continue
        # Doubling in `days` implies a daily rate of 2^(1/days) - 1.
        rate = (2 ** (1 / days) - 1) * 100
        found.append({"rate_pct": round(rate, 4), "period": "daily",
                      "per_year": 365,
                      "quote": _sentence(text, m.start(), m.end()),
                      "derived_from": f"doubling in {n} {unit}"})
    return found


def return_maths(text, promised_returns=None):
    """Compound the pitch's own claimed rate. Returns
    {'status': 'computed', ...} or {'status': 'not_claimed'} when the
    pitch claims no rate - then the UI shows nothing."""
    candidates = _candidates(text or "")
    if not candidates and promised_returns:
        candidates = _candidates(promised_returns)
    if not candidates:
        return {"status": "not_claimed",
                "detail": "No return rate was claimed, so there is "
                          "nothing to compound."}
    # The strongest claim is the receipt that matters.
    best = max(candidates,
               key=lambda c: (1 + c["rate_pct"] / 100) ** c["per_year"])
    rate, per_year, period = best["rate_pct"], best["per_year"], best["period"]
    principal = 1000
    try:
        multiple_1y = (1 + rate / 100) ** per_year
    except OverflowError:
        multiple_1y = float("inf")
    after_1y = principal * multiple_1y
    return {
        "status": "computed",
        "claimed_rate_pct": rate,
        "period": period,
        "quote": best["quote"],
        "derived_from": best.get("derived_from"),
        "principal": principal,
        "after_1y": after_1y if math.isfinite(after_1y) else None,
        "after_1y_display": (format_money(after_1y)
                             if math.isfinite(after_1y)
                             else "more than $1 × 10^308"),
        "multiple_1y_display": (
            f"{multiple_1y:,.0f}×" if multiple_1y < 1e6
            else format_money(multiple_1y).replace("$", "") + "×"),
        "formula": (f"$1,000 × (1 + {rate:g}%)^{per_year} "
                    f"({per_year} {period} periods in a year)"),
        "detail": (f"At the claimed {rate:g}% {period}, $1,000 would "
                   f"become {format_money(after_1y) if math.isfinite(after_1y) else 'an astronomically large sum'} "
                   "in one year if every period paid out and compounded. "
                   "Ask where that money comes from."),
    }


# --------------------------------------------------------------- feature 2
# OFAC SDN sanctioned-address screening. Official US Treasury download,
# free, no key: sanctionslistservice.ofac.treas.gov (verified live
# 13 Dec 2026: SDN_XML.ZIP, Publish_Date 12/10/2026, 1,082 crypto
# addresses). A dated snapshot ships in data/ so the check works even
# if the fetch is unreachable; a background refresh keeps it current.
# A match is a government designation, quoted as such. No match is
# stated as "not found on the list checked on <date>" - most scam
# wallets are not sanctioned, so absence proves nothing. If no list
# can be loaded at all, the check reports 'couldnt_check', never pass.

OFAC_URL = ("https://sanctionslistservice.ofac.treas.gov/api/"
            "PublicationPreview/exports/SDN_XML.ZIP")
OFAC_SNAPSHOT_PATH = (Path(__file__).resolve().parent.parent
                      / "data" / "ofac_sdn_addresses.json")
OFAC_REFRESH_AFTER_SECONDS = 24 * 3600
_UA = {"User-Agent": "InvestGuard/1.0 (pre-investment checker; "
                     "contact: repo owner)"}

_ADDRESS_PATTERNS = [
    # (chain label, regex) - strict lengths/charsets to avoid matching
    # ordinary words; order matters (EVM before generic base58).
    ("ETH/EVM", re.compile(r"\b0x[0-9a-fA-F]{40}\b")),
    ("BTC", re.compile(r"\bbc1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{38,59}\b")),
    ("BTC", re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b")),
    ("TRON", re.compile(r"\bT[a-km-zA-HJ-NP-Z1-9]{33}\b")),
    ("LTC", re.compile(r"\bltc1[qpzry9x8gf2tvdw0s3jn54khce6mua7l]{38,59}\b")),
    ("LTC", re.compile(r"\b[LM][a-km-zA-HJ-NP-Z1-9]{26,33}\b")),
    ("DOGE", re.compile(r"\bD[a-km-zA-HJ-NP-Z1-9]{33}\b")),
    ("XRP", re.compile(r"\br[a-km-zA-HJ-NP-Z1-9]{24,34}\b")),
    ("SOL", re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{43,44}\b")),
]


def extract_addresses(text):
    """Wallet addresses named in the pitch, de-duplicated, in order.
    Returns [{'address', 'chain'}]. Deterministic regex extraction;
    a mistyped address simply will not match any list."""
    found, seen = [], set()
    for chain, pattern in _ADDRESS_PATTERNS:
        for m in pattern.finditer(text or ""):
            address = m.group(0)
            if address in seen:
                continue
            # SOL pattern also matches long TRON/BTC strings already
            # claimed by an earlier, more specific pattern.
            if any(address in s or s in address for s in seen):
                continue
            seen.add(address)
            found.append({"address": address, "chain": chain})
    return found


def _normalise(address):
    """EVM and bech32 addresses are case-insensitive; base58
    (BTC legacy, TRON, LTC, DOGE, XRP, SOL) is case-sensitive."""
    if address.startswith(("0x", "0X", "bc1", "BC1", "ltc1", "LTC1")):
        return address.lower()
    return address


def parse_ofac_xml(xml_bytes):
    """SDN.XML bytes -> snapshot dict. Pure function, unit-tested
    against a real captured excerpt."""
    root = ElementTree.fromstring(xml_bytes)

    def tag(e):
        return e.tag.split("}")[-1]

    publish_date = None
    addresses = {}
    for entry in root:
        if tag(entry) == "publshInformation":
            for child in entry:
                if tag(child) == "Publish_Date":
                    publish_date = (child.text or "").strip()
            continue
        if tag(entry) != "sdnEntry":
            continue
        first = last = ""
        programs = []
        ids = []
        for child in entry:
            t = tag(child)
            if t == "firstName":
                first = child.text or ""
            elif t == "lastName":
                last = child.text or ""
            elif t == "programList":
                programs = [p.text for p in child if tag(p) == "program"]
            elif t == "idList":
                for idel in child:
                    fields = {tag(c): (c.text or "") for c in idel}
                    id_type = fields.get("idType", "")
                    if id_type.startswith("Digital Currency Address"):
                        ids.append((id_type.split("-")[-1].strip(),
                                    fields.get("idNumber", "").strip()))
        entity = f"{first} {last}".strip()
        for currency, address in ids:
            if not address:
                continue
            key = _normalise(address)
            if key in addresses:
                # Same address listed under more than one entity:
                # keep every attribution, quote the first.
                if entity not in addresses[key]["entities"]:
                    addresses[key]["entities"].append(entity)
            else:
                addresses[key] = {"currency": currency,
                                  "entities": [entity],
                                  "programs": programs}
    if not addresses:
        raise ValueError("no digital currency addresses in SDN file")
    return {"publish_date": publish_date, "addresses": addresses}


def fetch_ofac_snapshot(timeout=30):
    """Download the official SDN zip and parse it. Raises on failure."""
    req = urllib.request.Request(OFAC_URL, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = resp.read()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        xml_name = next(n for n in archive.namelist()
                        if n.upper().endswith(".XML"))
        snapshot = parse_ofac_xml(archive.read(xml_name))
    snapshot["fetched_at"] = datetime.now(timezone.utc).isoformat()
    snapshot["source"] = OFAC_URL
    return snapshot


_ofac_state = {"snapshot": None, "loaded_at": 0.0, "refreshing": False}
_ofac_lock = threading.Lock()


def _load_ofac_snapshot():
    """In-memory snapshot, loaded from the shipped data file on first
    use; background refresh when older than a day. Returns the
    snapshot dict or None if no list is available at all."""
    with _ofac_lock:
        if _ofac_state["snapshot"] is None:
            try:
                _ofac_state["snapshot"] = json.loads(
                    OFAC_SNAPSHOT_PATH.read_text(encoding="utf-8"))
                _ofac_state["loaded_at"] = time.time()
            except Exception:
                _ofac_state["snapshot"] = None
        snapshot = _ofac_state["snapshot"]
        stale = (snapshot is None
                 or time.time() - _ofac_state["loaded_at"]
                 > OFAC_REFRESH_AFTER_SECONDS)
        if stale and not _ofac_state["refreshing"]:
            _ofac_state["refreshing"] = True
            threading.Thread(target=_refresh_ofac, daemon=True).start()
        return snapshot


def _refresh_ofac():
    try:
        fresh = fetch_ofac_snapshot()
        with _ofac_lock:
            _ofac_state["snapshot"] = fresh
            _ofac_state["loaded_at"] = time.time()
        try:  # best effort; Render disk is ephemeral
            OFAC_SNAPSHOT_PATH.write_text(
                json.dumps(fresh), encoding="utf-8")
        except Exception:
            pass
    except Exception:
        pass  # keep serving the last-good snapshot; never empty the set
    finally:
        with _ofac_lock:
            _ofac_state["refreshing"] = False


def screen_addresses(addresses, snapshot=None):
    """Screen extracted addresses against the OFAC SDN list.
    addresses: extract_addresses() output. snapshot injectable for
    tests; None means load the real one. Returns evidence dict with
    status hit | no_hit | couldnt_check | not_applicable."""
    if not addresses:
        return {"status": "not_applicable",
                "detail": "No wallet address in the offer to screen."}
    if snapshot is None:
        snapshot = _load_ofac_snapshot()
    if not snapshot or not snapshot.get("addresses"):
        return {"status": "couldnt_check",
                "detail": "Could not load the OFAC sanctions list, so "
                          "the wallet address was not screened."}
    listed = snapshot["addresses"]
    publish_date = snapshot.get("publish_date") or "unknown date"
    results = []
    for item in addresses:
        hit = listed.get(_normalise(item["address"]))
        results.append({**item, "listed": bool(hit),
                        "entity": hit["entities"][0] if hit else None,
                        "currency": hit["currency"] if hit else None,
                        "programs": hit["programs"] if hit else []})
    hits = [r for r in results if r["listed"]]
    if hits:
        first = hits[0]
        detail = (f"Wallet address {first['address']} appears on the US "
                  f"OFAC sanctions list (SDN, published {publish_date}), "
                  f"listed under {first['entity']}"
                  + (f" ({', '.join(first['programs'])})"
                     if first["programs"] else "") + ".")
        status = "hit"
    else:
        detail = (f"{len(results)} wallet address(es) checked against "
                  f"the US OFAC sanctions list (SDN, published "
                  f"{publish_date}): not found. Most scam wallets are "
                  "not sanctioned, so this alone proves nothing.")
        status = "no_hit"
    return {"status": status, "detail": detail, "results": results,
            "list_publish_date": publish_date,
            "list_size": len(listed),
            "source": "US Treasury OFAC SDN list"}


# --------------------------------------------------------------- feature 3
# Wayback Machine first capture (Internet Archive CDX API, keyless,
# verified live 13 Dec 2026). First capture proves the site existed
# BY that date, not that it launched then; no captures proves only
# that the archive never captured it. Wording says exactly that.
# A flag fires only on a direct contradiction: the pitch claims years
# of history the archive does not support (folded into R3). Failure
# is reported as 'couldnt_check' in the receipt; like Safe Browsing
# it does not force CAUTION alone, because archive absence is no
# information either way.

_CLAIMED_SINCE_RE = re.compile(
    r"\b(?:since|founded in|established in|operating since|"
    r"in business since|trading since)\s+(20\d{2}|19\d{2})\b",
    re.IGNORECASE)
_CLAIMED_YEARS_RE = re.compile(
    r"\b(\d{1,2})\+?\s*years?\s+(?:of\s+)?"
    r"(?:experience|track record|in business|operating|history|"
    r"serving|trading)\b", re.IGNORECASE)


def extract_claimed_years(text, now=None):
    """Years of history the pitch claims, or None. Deterministic."""
    now = now or datetime.now(timezone.utc)
    claims = []
    for m in _CLAIMED_SINCE_RE.finditer(text or ""):
        years = now.year - int(m.group(1))
        if 0 < years <= 60:
            claims.append(years)
    for m in _CLAIMED_YEARS_RE.finditer(text or ""):
        years = int(m.group(1))
        if 0 < years <= 60:
            claims.append(years)
    return max(claims) if claims else None


def _fetch_wayback_cdx(domain, timeout=12):
    url = ("https://web.archive.org/cdx/search/cdx"
           f"?url={urllib.parse.quote(domain)}&output=json"
           "&fl=timestamp,original,statuscode&limit=5"
           "&filter=statuscode:200")
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def parse_wayback_cdx(rows):
    """CDX JSON rows -> earliest capture dict or None. Pure function."""
    captures = []
    for row in rows or []:
        if not row or row[0] == "timestamp":
            continue
        stamp = str(row[0])
        if len(stamp) >= 8 and stamp[:8].isdigit():
            captures.append(stamp)
    if not captures:
        return None
    earliest = min(captures)
    date = datetime.strptime(earliest[:8], "%Y%m%d").date()
    return {"timestamp": earliest, "date": date.isoformat()}


def check_wayback(domain, claimed_years=None, fetch=None, now=None):
    """First archived capture of the pitch domain. Returns evidence
    dict: status found | no_captures | couldnt_check |
    not_applicable, with archive link and contradiction flag data."""
    if not domain:
        return {"status": "not_applicable",
                "detail": "No website domain in the offer to check "
                          "against the archive."}
    domain = domain.strip().lower().removeprefix("www.")
    now = now or datetime.now(timezone.utc)
    try:
        rows = (fetch or _fetch_wayback_cdx)(domain)
    except Exception as e:
        return {"status": "couldnt_check", "domain": domain,
                "detail": "Could not check the Wayback Machine "
                          f"({type(e).__name__})."}
    capture = parse_wayback_cdx(rows)
    if capture is None:
        detail = (f"The Wayback Machine has no archived capture of "
                  f"{domain}. That proves only that the archive never "
                  "captured it - small or new sites often have none.")
        if claimed_years:
            detail += (f" The pitch claims {claimed_years} years of "
                       "history, none of it visible in the archive.")
        return {"status": "no_captures", "domain": domain,
                "claimed_years": claimed_years,
                "contradiction": bool(claimed_years and claimed_years >= 2),
                "detail": detail,
                "archive_url": f"https://web.archive.org/web/*/{domain}"}
    first = datetime.strptime(capture["date"], "%Y-%m-%d").date()
    age_days = (now.date() - first).days
    age_years = age_days / 365.25
    contradiction = bool(claimed_years and claimed_years >= 2
                         and age_years < claimed_years - 1)
    detail = (f"The Wayback Machine first captured {domain} on "
              f"{capture['date']} ({age_days:,} days ago). First "
              "capture proves the site existed by then, not that it "
              "launched then.")
    if contradiction:
        detail += (f" The pitch claims {claimed_years} years of "
                   "history - the archive does not support that.")
    return {"status": "found", "domain": domain,
            "first_capture": capture["date"], "age_days": age_days,
            "claimed_years": claimed_years,
            "contradiction": contradiction,
            "detail": detail,
            "archive_url": ("https://web.archive.org/web/"
                            f"{capture['timestamp']}/{domain}"),
            "source": "Internet Archive Wayback Machine"}


# --------------------------------------------------------------- feature 4
# Google Safe Browsing Lookup API v4 (official docs: free,
# non-commercial; POST safebrowsing.googleapis.com/v4/
# threatMatches:find). Terms require qualifying language and the
# attribution "Advisory provided by Google" - both built into the
# evidence detail. A hit flags R9; no hit is no information (fresh
# scam domains are not listed yet) and is worded that way; a missing
# key or API error is 'couldnt_check', never a pass, and does not
# force CAUTION alone (see rules.py). Key: SAFE_BROWSING_API_KEY,
# falling back to GOOGLE_API_KEY if that key's project has the Safe
# Browsing API enabled.

_SAFE_BROWSING_URL = ("https://safebrowsing.googleapis.com/v4/"
                      "threatMatches:find")
_THREAT_LABELS = {
    "SOCIAL_ENGINEERING": "deceptive (phishing/social engineering)",
    "MALWARE": "malware",
    "UNWANTED_SOFTWARE": "unwanted software",
    "POTENTIALLY_HARMFUL_APPLICATION": "a potentially harmful application",
}
_URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)


def extract_urls(text, domain=None, cap=5):
    """URLs to check: full URLs named in the pitch plus the bare
    domain as https://domain/. De-duplicated, capped."""
    urls = []
    for m in _URL_RE.finditer(text or ""):
        url = m.group(0).rstrip(".,;")
        if url not in urls:
            urls.append(url)
    if domain:
        bare = f"https://{domain.strip().lower().removeprefix('www.')}/"
        if bare not in urls:
            urls.append(bare)
    return urls[:cap]


def parse_safe_browsing(data, urls):
    """threatMatches:find response -> evidence dict. Pure function.
    Empty object {} means no matches (official docs)."""
    matches = (data or {}).get("matches") or []
    if not matches:
        return {"status": "no_hit",
                "detail": ("Google Safe Browsing does not list "
                           f"{', '.join(urls)} as deceptive or "
                           "malicious. New scam sites are usually not "
                           "listed yet, so this alone proves nothing. "
                           "Advisory provided by Google."),
                "urls_checked": urls, "matches": []}
    described = []
    for m in matches:
        label = _THREAT_LABELS.get(m.get("threatType"),
                                   (m.get("threatType") or "a threat")
                                   .lower().replace("_", " "))
        described.append(
            f"{(m.get('threat') or {}).get('url', 'the site')} is "
            f"listed as suspected {label}")
    return {"status": "hit",
            "detail": ("Google Safe Browsing lists this site as "
                       "potentially deceptive or malicious: "
                       + "; ".join(described)
                       + ". Advisory provided by Google."),
            "urls_checked": urls,
            "matches": [{"threat_type": m.get("threatType"),
                         "url": (m.get("threat") or {}).get("url")}
                        for m in matches],
            "source": "Google Safe Browsing"}


def check_safe_browsing(urls, api_key=None, post=None):
    """Lookup API call. api_key/post injectable for tests; defaults
    read SAFE_BROWSING_API_KEY or GOOGLE_API_KEY from the env."""
    if not urls:
        return {"status": "not_applicable",
                "detail": "No website URL in the offer to check with "
                          "Google Safe Browsing."}
    key = api_key if api_key is not None else (
        os.getenv("SAFE_BROWSING_API_KEY")
        or os.getenv("GOOGLE_API_KEY"))
    if not key:
        return {"status": "couldnt_check", "urls_checked": urls,
                "detail": "Could not check Google Safe Browsing "
                          "(no API key configured)."}
    body = json.dumps({
        "client": {"clientId": "investguard", "clientVersion": "1.0"},
        "threatInfo": {
            "threatTypes": list(_THREAT_LABELS),
            "platformTypes": ["ANY_PLATFORM"],
            "threatEntryTypes": ["URL"],
            "threatEntries": [{"url": u} for u in urls],
        }}).encode("utf-8")

    def _post():
        req = urllib.request.Request(
            f"{_SAFE_BROWSING_URL}?key={key}", data=body, method="POST",
            headers={**_UA, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))

    try:
        data = (post or _post)()
    except Exception as e:
        # 403 here usually means the Safe Browsing API is not enabled
        # on the key's Google Cloud project - say so, never guess.
        hint = (" (the Safe Browsing API may not be enabled for this "
                "key)" if "403" in str(e) else "")
        return {"status": "couldnt_check", "urls_checked": urls,
                "detail": "Could not check Google Safe Browsing "
                          f"({type(e).__name__}){hint}."}
    return parse_safe_browsing(data, urls)
