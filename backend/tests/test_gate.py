"""Evidence gate: each check must catch the kind of error it exists for."""
from app.planner.gate import Allowed, check_claim, gate

SIG = {"rest_drop_rate": {"feature": "rest_drop_rate", "label": "Pressure fall rate while the compressor rests",
                          "unit": "bar/min", "observed": 0.0991, "normal": 0.054, "z": 32.66, "direction": "higher"},
       "duty_cycle": {"feature": "duty_cycle", "label": "Share of time the compressor was running",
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
    r = check_claim("findings", "Pressure fall rate while the compressor rests is lower than normal.",
                    ["signal:rest_drop_rate"], A)
    assert r.check == "direction"


def test_invented_number():
    r = check_claim("findings", "Pressure fall rate while the compressor rests is 0.25 bar/min.",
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
    sig = dict(SIG, DV_pressure_mean={"feature": "DV_pressure_mean", "label": "Average air dryer discharge pressure",
                                      "unit": "bar", "observed": 0.4, "normal": 0.1, "z": 6.0, "direction": "higher"})
    a = Allowed(chunks=A.chunks, signals=sig)
    r = check_claim("findings", "Average air dryer discharge pressure is higher than normal.",
                    ["signal:DV_pressure_mean", "chunk:7"], a)
    assert r.check == "relevance"
