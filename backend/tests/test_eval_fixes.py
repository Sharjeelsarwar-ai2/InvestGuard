"""Eval-fix tests (13 Dec 2026): the failures behind the 9/25 live
eval, pinned with the exact labelled case texts. Product fixes only;
Hasnain's test set and labels are untouched.
Run: .venv/bin/python -m pytest tests/test_eval_fixes.py -q
(or plain: .venv/bin/python tests/test_eval_fixes.py)"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from crew import gate, runner, tools  # noqa: E402
from crew.rules import run_rules  # noqa: E402

CASES = {c["id"]: c for c in json.load(open(os.path.join(
    os.path.dirname(__file__), "..", "data", "test_set.json")))["cases"]}


def _rules(case_id, extracted=None, checks=None):
    ex = {"raw_text": CASES[case_id]["input"], **(extracted or {})}
    return run_rules(ex, checks or {"edgar_found": None,
                                     "domain_age_days": None})


def _flag_rules(result):
    return {f["rule"] for f in result["flags"]}


# ---------------------------------------------------------- gate fix
def test_legit_descriptions_pass_the_gate_with_names():
    for cid in [f"legit-{i:02d}" for i in range(1, 11)]:
        text = CASES[cid]["input"]
        extracted, _ = gate.apply_gate(
            {"is_investment_offer": False, "platform_name": None}, text)
        assert extracted["is_investment_offer"] is True, cid
        assert extracted["platform_name"], cid


def test_borderline_and_whatsapp_cases_pass_the_gate():
    for cid in ("borderline-01", "borderline-02", "borderline-03",
                "borderline-04", "borderline-05", "scam-09"):
        extracted, _ = gate.apply_gate(
            {"is_investment_offer": False}, CASES[cid]["input"])
        assert extracted["is_investment_offer"] is True, cid
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": False}, CASES["borderline-02"]["input"])
    assert extracted["platform_name"] == "Northstar Growth Strategy"
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": False}, CASES["scam-09"]["input"])
    assert extracted["contact_channel"] == "whatsapp"


def test_missing_extraction_still_reaches_a_verdict():
    # QA M1: Extractor 429s before producing anything -> extracted
    # is empty. The gate must synthesise from explicit text so the
    # deterministic path produces a degraded verdict, not no verdict.
    text = CASES["scam-09"]["input"]
    extracted, notes = gate.apply_gate({}, text)
    assert extracted["is_investment_offer"] is True
    assert extracted["contact_channel"] == "whatsapp"
    assert any("AI extraction was unavailable" in n for n in notes)
    result = run_rules({"raw_text": text, **extracted},
                       {"edgar_found": None, "domain_age_days": None})
    assert result["verdict"] in ("CAUTION", "DO_NOT_INVEST")
    # No investment signals + no extraction: nothing synthesised.
    extracted, notes = gate.apply_gate(
        {}, "What is the weather in Lahore tomorrow?")
    assert not extracted.get("is_investment_offer")
    assert notes == []


def test_genuinely_non_investment_text_stays_not_an_offer():
    for text in ("What is the weather in Lahore tomorrow?",
                 "Boil the pasta for nine minutes, then drain.",
                 "Please review my history homework essay."):
        extracted, notes = gate.apply_gate(
            {"is_investment_offer": False}, text)
        assert extracted["is_investment_offer"] is False, text
        assert notes == []


def test_name_fallback_never_invents():
    assert gate.extract_name_fallback(
        "A person says: I can help you invest.") is None
    assert gate.extract_name_fallback(
        CASES["legit-05"]["input"]) == "SPDR S&P 500 ETF Trust"
    # Quoted sentences and domains are not names (v2 eval extra R2s).
    assert gate.extract_name_fallback(CASES["borderline-01"]["input"]) \
        is None
    assert gate.extract_name_fallback(CASES["scam-08"]["input"]) is None
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True,
         "platform_name": "freshcapital.example"},
        CASES["scam-07"]["input"])
    assert extracted["platform_name"] is None
    assert extracted["website_domain"] == "freshcapital.example"


# ------------------------------------------------------ rule fixes
def test_scam03_form_d_accepted_fires_r4():
    r = _rules("scam-03")
    assert "R4" in _flag_rules(r)
    assert r["verdict"] == "DO_NOT_INVEST"


def test_scam01_no_extra_r7_but_scam06_keeps_r7():
    assert "R7" not in _flag_rules(_rules("scam-01"))
    assert "R1" in _flag_rules(_rules("scam-01"))
    assert "R7" in _flag_rules(_rules("scam-06"))


def test_scam09_whatsapp_only_fires_r2_and_r6():
    r = _rules("scam-09", {"contact_channel": "whatsapp"})
    assert _flag_rules(r) == {"R2", "R6"}
    assert r["verdict"] == "CAUTION"


def test_borderline05_whatsapp_with_presence_no_r6():
    r = _rules("borderline-05", {"contact_channel": "whatsapp"})
    assert "R6" not in _flag_rules(r)
    assert r["verdict"] == "CAUTION"  # EDGAR could not check
    assert r["unchecked"]


def test_borderline04_registry_error_stays_unchecked_not_r2():
    r = _rules("borderline-04")
    assert "R2" not in _flag_rules(r)
    assert r["verdict"] == "CAUTION" and r["unchecked"]


def test_scam07_stated_domain_age_fires_r3():
    r = _rules("scam-07", {"website_domain": "freshcapital.example"})
    assert {"R1", "R3"} <= _flag_rules(r)
    assert r["verdict"] == "DO_NOT_INVEST"
    assert [f["rule"] for f in r["flags"]].count("R3") == 1


def test_legit_safe_when_edgar_found():
    r = _rules("legit-01", {"platform_name": "Vanguard 500 Index Fund"},
               {"edgar_found": True, "domain_age_days": None})
    assert r["verdict"] == "SAFE" and r["flags"] == [] \
        and r["unchecked"] == []


# ------------------------------------------- deterministic EDGAR
def test_final_verdict_runs_edgar_itself():
    calls = []
    original = tools.check_edgar
    tools.check_edgar = lambda name: (
        calls.append(name),
        {"found": True, "detail": "filings found"})[1]
    events = []

    async def send(event):
        events.append(event)
    try:
        result = asyncio.run(runner._final_verdict(
            {"platform_name": "Vanguard 500 Index Fund"},
            CASES["legit-01"]["input"], {}, {}, send))
    finally:
        tools.check_edgar = original
    assert calls == ["Vanguard 500 Index Fund"]
    assert result["verdict"] == "SAFE"
    assert any(e.get("tool") == "check_edgar" for e in events)


def test_final_verdict_edgar_failure_is_couldnt_check():
    original = tools.check_edgar
    tools.check_edgar = lambda name: {"found": None,
                                      "detail": "could not check"}
    try:
        result = asyncio.run(runner._final_verdict(
            {"platform_name": "Vanguard 500 Index Fund"},
            CASES["legit-01"]["input"], {}, {},
            lambda event: asyncio.sleep(0)))
    finally:
        tools.check_edgar = original
    assert result["verdict"] == "CAUTION"  # never SAFE, never convict
    assert result["flags"] == [] and result["unchecked"]


# ------------------------------------- R2 flag-miss fixes (v3)
def test_scam07_domain_stem_name_is_not_a_claimed_entity():
    # Extractor turned freshcapital.example into "FreshCapital";
    # that name was never claimed, so no EDGAR R2 from it.
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True, "platform_name": "FreshCapital"},
        CASES["scam-07"]["input"])
    assert extracted["platform_name"] is None
    r = _rules("scam-07", extracted,
               {"edgar_found": None, "domain_age_days": None})
    assert _flag_rules(r) == {"R1", "R3"}
    assert r["verdict"] == "DO_NOT_INVEST" and r["unchecked"]


def test_claimed_entity_absent_from_edgar_still_flags_r2():
    # A name actually claimed in the text keeps full R2 semantics.
    text = "Invest with NovaYield Capital, guaranteed 3% daily returns."
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True,
         "platform_name": "NovaYield Capital"}, text)
    assert extracted["platform_name"] == "NovaYield Capital"
    r = run_rules({"raw_text": text, **extracted},
                  {"edgar_found": False, "domain_age_days": None})
    assert "R2" in _flag_rules(r)


def test_borderline02_no_legal_entity_registration_unknown():
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": False}, CASES["borderline-02"]["input"])
    assert extracted["platform_name"] == "Northstar Growth Strategy"
    assert extracted["registration_identity_unknown"] is True
    # Even if an EDGAR search ran and found nothing, absence for a
    # non-entity name is unknown, not an R2 flag; never SAFE.
    r = _rules("borderline-02", extracted,
               {"edgar_found": False, "domain_age_days": None})
    assert r["flags"] == [] and r["verdict"] == "CAUTION"
    assert r["unchecked"]


def test_borderline01_no_name_no_r2():
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True,
         "platform_name": "I can help you invest in a diversified "
                          "portfolio"},
        CASES["borderline-01"]["input"])
    assert extracted["platform_name"] is None
    r = _rules("borderline-01", extracted,
               {"edgar_found": None, "domain_age_days": None})
    assert r["flags"] == [] and r["verdict"] == "CAUTION"


def test_scam08_sentence_name_no_r2():
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True,
         "platform_name": "Transfer BTC to our private wallet to "
                          "activate your account"},
        CASES["scam-08"]["input"])
    assert extracted["platform_name"] is None
    r = _rules("scam-08", extracted,
               {"edgar_found": None, "domain_age_days": None})
    assert _flag_rules(r) == {"R4", "R5"}


def test_scam08_unevidenced_channel_no_r6():
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True, "contact_channel": "whatsapp"},
        CASES["scam-08"]["input"])
    assert extracted["contact_channel"] is None
    r = _rules("scam-08", extracted,
               {"edgar_found": None, "domain_age_days": None})
    assert _flag_rules(r) == {"R4", "R5"}
    # Evidenced channel still works (scam-09 WhatsApp in text).
    extracted, _ = gate.apply_gate(
        {"is_investment_offer": True, "contact_channel": "whatsapp"},
        CASES["scam-09"]["input"])
    assert extracted["contact_channel"] == "whatsapp"


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
