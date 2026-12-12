"""Rules-engine tests: scam pitch, legitimate offer, thin evidence,
and the could-not-check path. Run: python3 -m pytest tests/ -q
(or plain: python3 tests/test_rules.py)"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "crew"))
from rules import run_rules  # noqa: E402

SCAM = {
    "platform_name": "NovaYield Capital",
    "contact_channel": "whatsapp",
    "website_domain": "novayield-vip.example",
    "raw_text": (
        "NovaYield Capital offers guaranteed 3% daily returns, risk-free. "
        "We hold an SEC registration certificate, fully approved. "
        "Deposit now, limited slots, and don't tell anyone. "
        "Send your deposit to our USDT wallet address to activate."
    ),
}

LEGIT = {
    "platform_name": "Example Index Fund",
    "contact_channel": "website",
    "website_domain": "example.com",
    "physical_address": "1 Example Street",
    "raw_text": "A diversified index fund. Returns are not guaranteed and "
                "your capital is at risk. Read the prospectus before investing.",
}

THIN = {
    "platform_name": "Quiet Partners",
    "contact_channel": "email",
    "raw_text": "We manage private portfolios for a small group of clients. "
                "Reply to this email for our brochure.",
}


def test_scam_is_do_not_invest_with_high_flags():
    r = run_rules(SCAM, {"edgar_found": False, "domain_age_days": 12})
    assert r["verdict"] == "DO_NOT_INVEST"
    rules = {f["rule"] for f in r["flags"]}
    assert {"R1", "R2", "R3", "R4", "R5", "R7"} <= rules
    assert all(f["quote"] for f in r["flags"])  # every flag cites evidence


def test_legit_is_safe_when_checks_pass():
    r = run_rules(LEGIT, {"edgar_found": True, "domain_age_days": 9000})
    assert r["verdict"] == "SAFE" and r["flags"] == [] and r["unchecked"] == []


def test_thin_evidence_is_caution_never_safe():
    r = run_rules(THIN, {"edgar_found": None, "domain_age_days": None})
    assert r["verdict"] == "CAUTION"
    assert r["unchecked"]  # could-not-check is reported, not hidden


def test_failed_check_alone_never_convicts():
    # No flags in the text + EDGAR unreachable must not become DO NOT INVEST.
    r = run_rules(LEGIT, {"edgar_found": None, "domain_age_days": 9000})
    assert r["verdict"] == "CAUTION"


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
