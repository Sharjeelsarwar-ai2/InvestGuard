"""Tests for crew/checks.py evidence checks (13 Dec 2026 features).
Run: python3 tests/test_checks.py  (or pytest)"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "crew"))
from checks import format_money, return_maths  # noqa: E402


def test_daily_rate_compounds():
    r = return_maths("Our VIP platform gives guaranteed 3% daily returns, risk-free.")
    assert r["status"] == "computed"
    assert r["claimed_rate_pct"] == 3 and r["period"] == "daily"
    # 1.03^365 = ~48,482x -> ~$48.5 million per $1,000
    assert 48_000_000 < r["after_1y"] < 49_000_000, r["after_1y"]
    assert "million" in r["after_1y_display"]
    assert "3% daily" in r["quote"]


def test_monthly_and_annual_rates():
    r = return_maths("Earn 10% monthly profit with us.")
    assert r["status"] == "computed" and r["period"] == "monthly"
    assert abs(r["after_1y"] - 1000 * 1.1 ** 12) < 1
    r = return_maths("The fund targets a 12% annual return.")
    assert r["status"] == "computed" and r["period"] == "annual"
    assert abs(r["after_1y"] - 1120) < 0.01


def test_period_first_phrasing():
    r = return_maths("Daily returns of 2% paid to your wallet.")
    assert r["status"] == "computed" and r["claimed_rate_pct"] == 2


def test_doubling_claim_derives_rate():
    r = return_maths("Double your money in 30 days, guaranteed.")
    assert r["status"] == "computed"
    assert r["derived_from"] == "doubling in 30 days"
    assert r["after_1y"] > 1_000_000  # 2^(365/30) x $1,000


def test_no_rate_claimed_shows_nothing():
    r = return_maths("Returns depend on the market and are not guaranteed.")
    assert r["status"] == "not_claimed"


def test_fee_percentage_is_not_a_return():
    r = return_maths("We charge a 2% monthly management fee.")
    assert r["status"] == "not_claimed"


def test_strongest_claim_wins():
    r = return_maths("Earn 5% monthly, or 1% daily on the VIP plan.")
    assert r["period"] == "daily"  # 1% daily compounds far beyond 5% monthly


def test_promised_returns_fallback():
    r = return_maths("Join our platform today.", promised_returns="3% daily")
    assert r["status"] == "computed" and r["claimed_rate_pct"] == 3


def test_huge_numbers_display_sensibly():
    assert format_money(999) == "$999"
    assert format_money(1_234_567) == "$1.2 million"
    assert "× 10^" in format_money(5e25)
    r = return_maths("Guaranteed 50% daily returns!")
    assert r["status"] == "computed" and "× 10^" in r["after_1y_display"]




# ---------------------------------------------------------- OFAC (feature 2)
# Fixture: real excerpt of the official SDN.XML downloaded 13 Dec 2026
# (Publish_Date 12/10/2026), two entries carrying crypto addresses.
from checks import extract_addresses, parse_ofac_xml, screen_addresses  # noqa: E402

_FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures",
                        "ofac_sdn_excerpt.xml")
_SNAPSHOT = parse_ofac_xml(open(_FIXTURE, "rb").read())
_LISTED_TRON = "TNiq9AXBp9EjUqhDhrwrfvAA8U3GUQZH81"
_LISTED_BTC = "149w62rY42aZBox8fGcmqNsXUzSStKeq8C"


def test_ofac_parse_real_excerpt():
    assert _SNAPSHOT["publish_date"] == "12/10/2026"
    assert _LISTED_TRON in _SNAPSHOT["addresses"]
    entry = _SNAPSHOT["addresses"][_LISTED_TRON]
    assert entry["currency"] == "TRX" and entry["entities"]


def test_extract_addresses_per_chain():
    text = (
        "Send ETH to 0x742d35Cc6634C0532925a3b844Bc454e4438f44e or "
        "BTC bc1qar0s7ekyg56qvd9z4r3ut3g0y5vpxx5j9sjqv or "
        f"USDT {_LISTED_TRON} or legacy {_LISTED_BTC}.")
    found = {(a["chain"], a["address"]) for a in extract_addresses(text)}
    assert ("ETH/EVM", "0x742d35Cc6634C0532925a3b844Bc454e4438f44e") in found
    assert any(c == "BTC" and a.startswith("bc1q") for c, a in found)
    assert ("TRON", _LISTED_TRON) in found
    assert ("BTC", _LISTED_BTC) in found


def test_extract_no_false_positives_on_prose():
    text = ("The Vanguard Total Stock Market Index Fund seeks to track "
            "the performance of a benchmark index. Email us at "
            "hello@example.com or visit vanguard.com for the prospectus.")
    assert extract_addresses(text) == []


def test_ofac_hit_is_quoted_with_entity_and_date():
    r = screen_addresses([{"address": _LISTED_TRON, "chain": "TRON"}],
                         snapshot=_SNAPSHOT)
    assert r["status"] == "hit"
    assert "OFAC" in r["detail"] and "12/10/2026" in r["detail"]
    assert r["results"][0]["listed"] is True


def test_ofac_no_hit_states_absence_honestly():
    clean = "T" + "A" * 33
    r = screen_addresses([{"address": clean, "chain": "TRON"}],
                         snapshot=_SNAPSHOT)
    assert r["status"] == "no_hit"
    assert "not found" in r["detail"] and "proves nothing" in r["detail"]


def test_ofac_base58_is_case_sensitive():
    altered = _LISTED_TRON[:2] + _LISTED_TRON[2].swapcase() + _LISTED_TRON[3:]
    r = screen_addresses([{"address": altered, "chain": "TRON"}],
                         snapshot=_SNAPSHOT)
    assert r["status"] == "no_hit"  # a different address, not a match


def test_ofac_evm_is_case_insensitive():
    snap = {"publish_date": "12/10/2026", "addresses": {
        "0x742d35cc6634c0532925a3b844bc454e4438f44e": {
            "currency": "ETH", "entities": ["EXAMPLE ENTITY"],
            "programs": ["SDGT"]}}}
    r = screen_addresses(
        [{"address": "0x742d35Cc6634C0532925a3b844Bc454e4438f44e",
          "chain": "ETH/EVM"}], snapshot=snap)
    assert r["status"] == "hit"


def test_ofac_unavailable_is_couldnt_check_never_pass():
    r = screen_addresses([{"address": _LISTED_TRON, "chain": "TRON"}],
                         snapshot={"publish_date": None, "addresses": {}})
    assert r["status"] == "couldnt_check"


def test_ofac_not_applicable_without_address():
    assert screen_addresses([], snapshot=_SNAPSHOT)["status"] == "not_applicable"


# ------------------------------------------------------- Wayback (feature 3)
# CDX rows below are real responses captured 13 Dec 2026.
from checks import check_wayback, extract_claimed_years, parse_wayback_cdx  # noqa: E402

_VANGUARD_CDX = [["timestamp", "original", "statuscode"],
                 ["19970416204627", "http://www.vanguard.com:80/", "200"],
                 ["19970613204811", "http://www.vanguard.com:80/", "200"]]


def test_wayback_parse_earliest_capture():
    cap = parse_wayback_cdx(_VANGUARD_CDX)
    assert cap["date"] == "1997-04-16"
    assert parse_wayback_cdx([]) is None
    assert parse_wayback_cdx([["timestamp", "original", "statuscode"]]) is None


def test_wayback_found_with_archive_link():
    r = check_wayback("vanguard.com", fetch=lambda d: _VANGUARD_CDX)
    assert r["status"] == "found" and r["first_capture"] == "1997-04-16"
    assert r["archive_url"].startswith("https://web.archive.org/web/1997")
    assert r["contradiction"] is False


def test_wayback_no_captures_worded_honestly():
    r = check_wayback("novayield-vip.com", fetch=lambda d: [])
    assert r["status"] == "no_captures"
    assert "never captured it" in r["detail"]
    assert r["contradiction"] is False  # no history claimed


def test_wayback_contradiction_when_history_claimed():
    r = check_wayback("novayield-vip.com", claimed_years=6,
                      fetch=lambda d: [])
    assert r["contradiction"] is True
    recent = [["timestamp", "original", "statuscode"],
              ["20261101000000", "http://x.example/", "200"]]
    r = check_wayback("x.example", claimed_years=6, fetch=lambda d: recent)
    assert r["status"] == "found" and r["contradiction"] is True


def test_wayback_failure_is_couldnt_check():
    def boom(domain):
        raise TimeoutError("slow")
    r = check_wayback("example.com", fetch=boom)
    assert r["status"] == "couldnt_check"
    assert check_wayback(None)["status"] == "not_applicable"


def test_claimed_years_extraction():
    assert extract_claimed_years("Operating since 2018, trusted.") >= 7
    assert extract_claimed_years("6 years of experience in trading") == 6
    assert extract_claimed_years("Returns are not guaranteed.") is None


# ------------------------------------------------- Safe Browsing (feature 4)
# Response shapes per official Lookup API v4 docs: {} = no matches,
# matches[] carries threatType + threat.url.
from checks import check_safe_browsing, extract_urls, parse_safe_browsing  # noqa: E402


def test_extract_urls_from_pitch_and_domain():
    urls = extract_urls("Details at https://novayield-vip.com/join, hurry.",
                        "novayield-vip.com")
    assert urls[0] == "https://novayield-vip.com/join"
    assert "https://novayield-vip.com/" in urls
    assert extract_urls("no links here") == []


def test_safe_browsing_no_hit_worded_honestly():
    r = parse_safe_browsing({}, ["https://example.com/"])
    assert r["status"] == "no_hit"
    assert "proves nothing" in r["detail"]
    assert "Advisory provided by Google" in r["detail"]


def test_safe_browsing_hit_with_qualifying_language():
    data = {"matches": [{"threatType": "SOCIAL_ENGINEERING",
                         "platformType": "ANY_PLATFORM",
                         "threat": {"url": "https://bad.example/"},
                         "cacheDuration": "300s"}]}
    r = parse_safe_browsing(data, ["https://bad.example/"])
    assert r["status"] == "hit"
    assert "potentially" in r["detail"]  # required qualifying language
    assert "Advisory provided by Google" in r["detail"]


def test_safe_browsing_no_key_is_couldnt_check():
    r = check_safe_browsing(["https://example.com/"], api_key="")
    assert r["status"] == "couldnt_check"
    assert check_safe_browsing([], api_key="x")["status"] == "not_applicable"


def test_safe_browsing_api_error_is_couldnt_check():
    def boom():
        raise Exception("HTTP Error 403: Forbidden")
    r = check_safe_browsing(["https://example.com/"], api_key="k",
                            post=boom)
    assert r["status"] == "couldnt_check"
    assert "not be enabled" in r["detail"]


def test_safe_browsing_live_shape_via_injected_post():
    r = check_safe_browsing(["https://example.com/"], api_key="k",
                            post=lambda: {})
    assert r["status"] == "no_hit"

if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
