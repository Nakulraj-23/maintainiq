"""Evidence gate: each check must catch the kind of error it exists for."""
from app.planner.gate import Allowed, check_claim, gate

SIG = {"rest_drop_rate": {"feature": "rest_drop_rate", "label": "Pressure drop while the compressor is off",
                          "unit": "bar/min", "observed": 0.0991, "normal": 0.054, "z": 32.66, "direction": "higher"},
       "duty_cycle": {"feature": "duty_cycle", "label": "Time the compressor was running",
                      "unit": "fraction", "observed": 0.37, "normal": 0.2, "z": 1.9, "direction": "higher"}}
A = Allowed(chunks={7: "Air leak Symptoms Reservoir pressure falls faster than normal while the compressor rests. "
                       "The compressor starts more often.",
                    8: "Air leak Checks Apply leak-detection spray to joints."},
            signals=SIG, tools={"estimate_cost": {"total_inr": 4375.0}})


def test_valid_claim_passes():
    r = check_claim("findings", "Reservoir pressure falls faster while the compressor rests.",
                    ["signal:rest_drop_rate", "chunk:7"], A)
    assert r.kept, r.reason


def test_no_reference():
    assert check_claim("findings", "There is an air leak.", [], A).check == "has_ref"


def test_fabricated_reference():
    assert check_claim("findings", "Reservoir pressure falls.", ["chunk:99"], A).check == "ref_exists"
    assert check_claim("findings", "Motor current is high.", ["signal:Motor_current_mean"], A).check == "ref_exists"


def test_wrong_direction():
    r = check_claim("findings", "Pressure drop while the compressor is off is lower than normal.",
                    ["signal:rest_drop_rate"], A)
    assert r.check == "direction"


def test_invented_number():
    r = check_claim("findings", "Pressure drop while the compressor is off is 0.25 bar/min.",
                    ["signal:rest_drop_rate"], A)
    assert r.check == "numbers"
    ok = check_claim("findings", "The compressor ran 37% of the time.", ["signal:duty_cycle"], A)
    assert ok.check != "numbers"


def test_unsupported_by_cited_passage():
    r = check_claim("checks", "Replace the motor bearings and recalibrate the governor.", ["chunk:8"], A)
    assert r.check == "support"


def test_tool_numbers():
    assert check_claim("notes", "Estimated cost is 4375 INR.", ["tool:estimate_cost"], A).kept


def test_verdicts():
    good = {"text": "Reservoir pressure falls faster while the compressor rests.", "refs": ["chunk:7"]}
    bad = {"text": "Bearings are worn.", "refs": ["chunk:8"]}
    assert gate({"failure_mode": "air-leak", "findings": [good]}, A, {"air-leak"})["verdict"] == "supported"
    assert gate({"failure_mode": "air-leak", "findings": [good], "checks": [bad]}, A, {"air-leak"})["verdict"] == "partial"
    assert gate({"failure_mode": "air-leak", "findings": [bad]}, A, {"air-leak"})["verdict"] == "abstain"
    assert gate({"failure_mode": "made-up", "findings": [good]}, A, {"air-leak"})["verdict"] == "abstain"


def test_more_less_direction():
    r = check_claim("findings", "The compressor ran less of the time than normal.", ["signal:duty_cycle"], A)
    assert r.check == "direction"


def test_gate_stress_catches_all_injected_errors():
    from app.evaluation import gate_stress
    g = gate_stress()
    assert g["caught"] == g["injected"] and g["correct_wrongly_removed"] == 0


def test_irrelevant_passage_cannot_back_a_finding():
    sig = dict(SIG, DV_pressure_mean={"feature": "DV_pressure_mean", "label": "Air dryer pressure",
                                      "unit": "bar", "observed": 0.4, "normal": 0.1, "z": 6.0, "direction": "higher"})
    a = Allowed(chunks=A.chunks, signals=sig)
    r = check_claim("findings", "Air dryer pressure is higher than normal.",
                    ["signal:DV_pressure_mean", "chunk:7"], a)
    # The reading is true, so it is kept, but it cannot prove the air leak.
    assert r.kept and r.check == "reading_only"
    only = {"text": "Air dryer pressure is higher than normal.", "refs": ["signal:DV_pressure_mean", "chunk:7"]}
    assert gate({"failure_mode": "air-leak", "findings": [only]}, a, {"air-leak"})["verdict"] == "abstain"
    bad = check_claim("findings", "Air dryer pressure is higher, so the air leak is getting worse.",
                      ["signal:DV_pressure_mean", "chunk:7"], a)
    assert not bad.kept


# Wrong removals found by hand-labelling the 20 Dec real-AI run (docs/results/llm_eval_2026-12-20.labels.md).
SEP = {"H1_mean": {"feature": "H1_mean", "label": "Oil separator pressure", "unit": "bar", "observed": -0.0075,
                   "normal": 8.3, "z": -32.6, "direction": "lower"},
       "TP2_mean": {"feature": "TP2_mean", "label": "Compressor output pressure", "unit": "bar", "observed": 8.27,
                    "normal": 0.626, "z": 49.92, "direction": "higher"},
       "starts": {"feature": "starts", "label": "Times the compressor switched on", "unit": "count",
                  "observed": 0, "normal": 2, "z": -10.88, "direction": "lower"}}
B = Allowed(chunks={41: "Separator clogging Symptoms Pressure at the cyclonic separator is unusual relative to "
                        "compressor outlet pressure, showing a larger drop across the separator.",
                    43: "Separator clogging Checks Inspect the scavenge line."}, signals=SEP)


def test_typographic_minus_and_signed_z_are_real_numbers():
    r = check_claim("findings", "Oil separator pressure is \u20130.0075 bar, far below the normal 8.3 bar (z=\u201332.6)",
                    ["signal:H1_mean"], B)
    assert r.kept, r.reason


def test_citation_tag_in_text_is_not_a_number():
    assert check_claim("checks", "Inspect the scavenge line for blockage (chunk:43).", ["chunk:43"], B).kept


def test_direction_word_about_another_thing_is_ignored():
    r = check_claim("findings", "Oil separator pressure is -0.0075 bar versus normal 8.3 bar while compressor outlet "
                    "pressure is 8.27 bar versus normal 0.626 bar, showing a large pressure drop across the separator",
                    ["signal:H1_mean", "signal:TP2_mean", "chunk:41"], B)
    assert r.check != "direction", r.reason
    r = check_claim("findings", "The compressor switched on 0 times versus normal 2, meaning it stays on, "
                    "with longer run time.", ["signal:starts"], B)
    assert r.check != "direction", r.reason
    wrong = check_claim("findings", "The compressor switched on more often than normal.", ["signal:starts"], B)
    assert wrong.check == "direction"


def test_citations_written_in_the_sentence_are_used():
    item = {"text": "Inspect the scavenge line (chunk:43).", "refs": []}
    out = gate({"failure_mode": "sep", "checks": [item]}, B, {"sep"})
    assert out["kept"] and out["kept"][0]["refs"] == ["chunk:43"]
    fake = {"text": "Inspect the scavenge line (chunk:99).", "refs": []}
    assert gate({"failure_mode": "sep", "checks": [fake]}, B, {"sep"})["removed"][0]["check"] == "ref_exists"
