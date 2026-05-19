
from fastapi.testclient import TestClient

from app.main import app
from app.cases import load_cases
from app.judge import judge_contradiction
from app.claims import extract_claims


def test_three_cases_have_required_guardrails():
    cases = load_cases()
    assert len(cases) >= 3
    for case in cases.values():
        assert case.truth
        assert case.timeline
        assert len(case.evidence) >= 2
        assert case.allowed_lies
        assert case.deny_allow_matrix
        assert set(case.deny_allow_matrix.values()) <= {"allow", "deny"}


def test_claim_extraction_records_structured_claims():
    claims = extract_claims("Я был в библиотеке в 21:00 и не видел нож.", speaker="suspect")
    assert claims
    assert all(c.speaker == "suspect" and c.text for c in claims)
    assert any("21:00" in c.text or "библиотеке" in c.text for c in claims)


def test_judge_verdict_classes_strong_weak_none():
    cases = load_cases()
    case = cases["museum_watch"]
    strong = judge_contradiction(case, ["Я был в библиотеке в 21:00"], "Он сказал библиотека в 21:00, но камера у витрины показала его в 21:05")
    weak = judge_contradiction(case, ["Мне нужны были деньги"], "У него мотив: долги и интерес к страховке")
    none = judge_contradiction(case, ["Я пил чай"], "Он нервничал")
    assert strong.strength == "proven_contradiction"
    assert strong.classification in {"evidence_contradiction", "temporal_impossibility", "self_contradiction"}
    assert weak.strength == "weak_contradiction"
    assert weak.classification == "motive_exposure"
    assert none.strength == "no_contradiction"


def test_api_full_game_cycle_and_verdict_payload():
    client = TestClient(app)
    health = client.get("/api/health")
    assert health.status_code == 200
    started = client.post("/api/cases/museum_watch/start").json()
    sid = started["session_id"]
    msg = client.post(f"/api/sessions/{sid}/message", json={"message":"Где вы были в 21:00?"})
    assert msg.status_code == 200
    body = msg.json()
    assert body["suspect_reply"]
    assert body["claim_log"]
    verdict = client.post(f"/api/sessions/{sid}/contradiction", json={"explanation":"Он сказал библиотека в 21:00, но камера у витрины показала его в 21:05"})
    assert verdict.status_code == 200
    vb = verdict.json()
    assert vb["verdict"]["strength"] == "proven_contradiction"
    assert vb["conflicts"]


def test_suspect_fallback_stays_inside_selected_case(monkeypatch):
    from app.models import GameSession
    from app.suspect import suspect_reply
    import app.suspect as suspect_module
    monkeypatch.setattr(suspect_module.gemini, "enabled", False)
    case = load_cases()["clinic_poison"]
    reply, source = suspect_reply(case, GameSession(id="t", case_id=case.id), "Где вы были в 08:40?")
    assert source == "fallback"
    assert "08:15" in reply or "терминал" in reply
    assert "библиотек" not in reply.lower()
    assert "витрин" not in reply.lower()
