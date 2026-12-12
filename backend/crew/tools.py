"""InvestGuard live-check tools: SEC EDGAR + RDAP domain age.

Both free and keyless. Every failure returns 'could not check'
(found/age = None) - the Verifier must never answer from its own
knowledge when a tool fails (architecture, spike notes 11 Dec).
Stdlib only, so nothing to install on Render beyond the app itself.

Web search priority (Sharjeel's call, 12 Dec): Google Search
grounding first, Tavily as fallback. The grounding call is made
directly through the genai SDK inside the search_web function tool,
NOT via ADK's built-in GoogleSearchTool: live-tested 12 Dec, that
tool's internal sub-agent returned 429 RESOURCE_EXHAUSTED on the
free-tier key twice while sibling model calls succeeded, and its
failure killed the whole crew run - a fallback after it could never
execute. Same Gemini grounding, wrapped so a 429 falls through to
Tavily (TAVILY_API_KEY env) instead of ending the run. Search is
bonus evidence only; EDGAR + RDAP + rules carry the verdict, and
every failure path returns 'could not check', never an exception.
DuckDuckGo lite serves a block page to datacenter IPs - not used.
"""
import json
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone

_UA = {"User-Agent": "InvestGuard hackathon demo (contact: repo owner)"}
_TIMEOUT = 10


def _get_json(url):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def check_edgar(name):
    """SEC EDGAR full-text search. Returns {'found': True/False/None,
    'detail': str}. None = could not check."""
    if not name:
        return {"found": None, "detail": "no platform/advisor name to check"}
    q = urllib.parse.quote(f'"{name}"')
    try:
        data = _get_json(f"https://efts.sec.gov/LATEST/search-index?q={q}")
        total = data.get("hits", {}).get("total", {}).get("value")
        if total is None:
            return {"found": None, "detail": "EDGAR response not understood"}
        return {"found": total > 0,
                "detail": f"{total} EDGAR filing(s) mention '{name}'"}
    except Exception as e:  # network, HTTP, parse - all honest failures
        return {"found": None, "detail": f"could not check EDGAR ({type(e).__name__})"}


def check_domain_age(domain):
    """RDAP lookup. Returns {'age_days': int/None,
    'registered': 'YYYY-MM-DD'/None, 'detail': str}.

    Tries the authoritative Verisign RDAP for .com/.net first, then
    the rdap.org redirector, with retries: live-tested 12 Dec, single
    attempts intermittently die with RemoteDisconnected/TimeoutError
    from datacenter egress, while a retry usually lands in <1s."""
    if not domain:
        return {"age_days": None, "registered": None, "detail": "no domain in the offer"}
    domain = domain.strip().lower().removeprefix("www.")
    quoted = urllib.parse.quote(domain)
    endpoints = []
    if domain.endswith(".com"):
        endpoints.append(f"https://rdap.verisign.com/com/v1/domain/{quoted}")
    elif domain.endswith(".net"):
        endpoints.append(f"https://rdap.verisign.com/net/v1/domain/{quoted}")
    endpoints.append(f"https://rdap.org/domain/{quoted}")
    last_error = None
    for attempt in range(3):
        url = endpoints[attempt % len(endpoints)]
        try:
            data = _get_json(url)
        except Exception as e:  # network, HTTP, parse - retry, then honest failure
            last_error = e
            continue
        for ev in data.get("events", []):
            if ev.get("eventAction") == "registration":
                reg = datetime.fromisoformat(ev["eventDate"].replace("Z", "+00:00"))
                age = (datetime.now(timezone.utc) - reg).days
                return {"age_days": age, "registered": reg.date().isoformat(),
                        "detail": f"{domain} registered {reg.date().isoformat()} ({age} days ago)"}
        return {"age_days": None, "registered": None,
                "detail": f"RDAP gave no registration date for {domain}"}
    return {"age_days": None, "registered": None,
            "detail": f"could not check domain age ({type(last_error).__name__})"}



def _search_google_grounding(query, max_results=5):
    """Google Search grounding via the genai SDK (the same grounding
    ADK's built-in tool uses). Returns results list or raises."""
    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=os.getenv("GOOGLE_API_KEY"),
        http_options=types.HttpOptions(timeout=20000))
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=(f"Search the web for: {query}. Summarise any "
                  "complaints, warnings or reviews you find, with "
                  "sources. If nothing relevant, say so."),
        config=types.GenerateContentConfig(
            tools=[types.Tool(google_search=types.GoogleSearch())]))
    results = []
    try:
        metadata = resp.candidates[0].grounding_metadata
        for chunk in (metadata.grounding_chunks or [])[:max_results]:
            web = getattr(chunk, "web", None)
            if web and getattr(web, "uri", None):
                results.append({"title": getattr(web, "title", "") or "",
                                "snippet": "",
                                "url": web.uri})
    except Exception:
        pass  # grounding metadata is best-effort; text below still counts
    text = (resp.text or "").strip()
    if text:
        results.insert(0, {"title": "Google Search summary",
                           "snippet": text[:600], "url": ""})
    if not results:
        raise ValueError("grounding returned nothing")
    return results[:max_results + 1]


def _search_tavily(query, max_results=5):
    """Tavily search. Returns results list or raises."""
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        raise ValueError("TAVILY_API_KEY not set")
    body = json.dumps({
        "query": query,
        "search_depth": "basic",
        "max_results": max_results,
        "include_answer": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.tavily.com/search", data=body, method="POST",
        headers={**_UA, "Content-Type": "application/json",
                 "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as r:
        data = json.loads(r.read().decode("utf-8", "replace"))
    return [{
        "title": item.get("title", ""),
        "snippet": (item.get("content") or "")[:300],
        "url": item.get("url", ""),
    } for item in data.get("results", [])[:max_results]]


def search_web(query, max_results=5):
    """Web search: Google Search grounding first, Tavily fallback.

    Returns {'results': [{'title', 'snippet', 'url'}], 'detail': str,
    'source': 'google' | 'tavily' | None}. Bonus evidence only - it
    never changes the verdict. Every failure returns empty results
    with a 'could not check' detail, never an exception."""
    if not query:
        return {"results": [], "source": None, "detail": "no name to search"}
    google_error = None
    try:
        results = _search_google_grounding(query, max_results)
        return {"results": results, "source": "google",
                "detail": f"{len(results)} web result(s) for '{query}' "
                          "via Google Search"}
    except Exception as e:  # 429 rate limit lands here -> Tavily fallback
        google_error = f"{type(e).__name__}"
    try:
        results = _search_tavily(query, max_results)
        if results:
            return {"results": results, "source": "tavily",
                    "detail": f"{len(results)} web result(s) for '{query}' "
                              f"via Tavily (Google Search failed: {google_error})"}
        return {"results": [], "source": "tavily",
                "detail": f"web search found nothing for '{query}' "
                          f"(Google Search failed: {google_error})"}
    except Exception as e:
        return {"results": [], "source": None,
                "detail": "could not check web search "
                          f"(Google: {google_error}, Tavily: {e})"}
