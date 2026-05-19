from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"


def test_each_case_has_dedicated_sprite_sheet_and_frontend_mapping():
    js = (FRONT / "app.js").read_text(encoding="utf-8")
    css = (FRONT / "style.css").read_text(encoding="utf-8")
    for case_id in ["museum_watch", "clinic_poison", "server_room"]:
        rel = f"assets/sprites/{case_id}-sheet.svg"
        sheet = FRONT / rel
        assert sheet.exists(), rel
        text = sheet.read_text(encoding="utf-8")
        assert "data-frame=\"neutral\"" in text
        assert "data-frame=\"nervous\"" in text
        assert "data-frame=\"angry\"" in text
        assert case_id in js
    assert "setCaseSprite" in js
    assert "background-position" in css


def test_live_capabilities_endpoint_is_safe_and_env_driven():
    client = TestClient(app)
    r = client.get("/api/live/capabilities")
    assert r.status_code == 200
    data = r.json()
    assert data["text_model"] == "gemini-3.1-flash-lite"
    assert data["live_model"]
    assert data["audio_model"]
    assert data["websocket_path_template"] == "/api/live/{session_id}"
    assert data["input_mime_type"] == "audio/pcm;rate=16000"
    assert "GEMINI_API_KEY" not in str(data)
    assert "AIza" not in str(data)


def test_live_websocket_fallback_contract_without_gemini_key(monkeypatch):
    import app.live as live_module
    monkeypatch.setattr(live_module, "gemini_live_configured", lambda: False)
    client = TestClient(app)
    started = client.post("/api/cases/museum_watch/start").json()
    sid = started["session_id"]
    with client.websocket_connect(f"/api/live/{sid}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "ready"
        assert hello["provider"] in {"fallback", "gemini_live"}
        ws.send_json({"type": "text", "text": "Где вы были в 21:00?"})
        msg = ws.receive_json()
        assert msg["type"] == "transcript"
        assert msg["suspect_reply"]
        assert msg["source"] == "fallback"
        ws.send_json({"type": "audio_chunk", "audio_base64": "AAAA"})
        ack = ws.receive_json()
        assert ack["type"] == "audio_ack"
        assert ack["input_audio_bytes"] > 0
