from __future__ import annotations

import base64
import os
from typing import Any

from fastapi import WebSocket

from .llm import DEFAULT_MODEL, LIVE_MODEL

LIVE_AUDIO_MODEL = os.getenv("GEMINI_LIVE_AUDIO_MODEL", "gemini-2.5-flash-native-audio-latest")
LIVE_INPUT_MIME_TYPE = "audio/pcm;rate=16000"


def gemini_live_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY"))


def live_capabilities() -> dict[str, Any]:
    return {
        "configured": gemini_live_configured(),
        "provider": "gemini_live" if gemini_live_configured() else "fallback",
        "text_model": os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        "live_model": LIVE_MODEL,
        "audio_model": LIVE_AUDIO_MODEL,
        "websocket_path_template": "/api/live/{session_id}",
        "input_mime_type": LIVE_INPUT_MIME_TYPE,
        "input_sample_rate_hz": 16000,
        "response_modalities": ["AUDIO"],
        "browser_requires_secure_context": True,
    }


async def _send_gemini_audio_once(audio_base64: str) -> dict[str, Any]:
    """Best-effort Live API bridge for one utterance. Fails closed to caller.

    Product path streams browser PCM16 chunks to this helper. Tests do not require a
    real key; when configured in a demo environment this uses google-genai Live.
    """
    try:
        from google import genai  # type: ignore
        from google.genai import types  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on optional SDK import details
        raise RuntimeError(f"google-genai unavailable: {exc}") from exc

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY missing")

    audio = base64.b64decode(audio_base64 or "")
    client = genai.Client(api_key=api_key)
    config = {
        "response_modalities": ["AUDIO"],
        "speech_config": {
            "voice_config": {
                "prebuilt_voice_config": {"voice_name": os.getenv("GEMINI_LIVE_VOICE", "Aoede")}
            }
        },
    }
    output_audio_bytes = 0
    async with client.aio.live.connect(model=LIVE_AUDIO_MODEL, config=config) as session:
        await session.send_realtime_input(
            audio=types.Blob(data=audio, mime_type=LIVE_INPUT_MIME_TYPE)
        )
        await session.send_realtime_input(audio_stream_end=True)
        async for response in session.receive():
            server_content = getattr(response, "server_content", None)
            model_turn = getattr(server_content, "model_turn", None)
            for part in getattr(model_turn, "parts", []) or []:
                inline = getattr(part, "inline_data", None)
                data = getattr(inline, "data", None)
                if data:
                    output_audio_bytes += len(data)
            if getattr(server_content, "turn_complete", False):
                break
    return {"output_audio_bytes": output_audio_bytes, "model": LIVE_AUDIO_MODEL}


async def handle_live_socket(websocket: WebSocket, *, session_id: str, on_text):
    await websocket.accept()
    provider = "gemini_live" if gemini_live_configured() else "fallback"
    await websocket.send_json({
        "type": "ready",
        "provider": provider,
        "session_id": session_id,
        "input_mime_type": LIVE_INPUT_MIME_TYPE,
        "audio_model": LIVE_AUDIO_MODEL,
    })
    input_audio_bytes = 0
    while True:
        msg = await websocket.receive_json()
        kind = msg.get("type")
        if kind == "close":
            await websocket.send_json({"type": "closed"})
            return
        if kind == "text":
            reply, source = on_text(str(msg.get("text", "")))
            await websocket.send_json({
                "type": "transcript",
                "session_id": session_id,
                "suspect_reply": reply,
                "source": source,
            })
            continue
        if kind == "audio_chunk":
            audio_base64 = str(msg.get("audio_base64", ""))
            try:
                raw = base64.b64decode(audio_base64 or "", validate=False)
            except Exception:
                raw = b""
            input_audio_bytes += len(raw)
            if gemini_live_configured() and len(raw) >= 3200:
                try:
                    result = await _send_gemini_audio_once(audio_base64)
                    await websocket.send_json({
                        "type": "audio_response",
                        "provider": "gemini_live",
                        "input_audio_bytes": input_audio_bytes,
                        **result,
                    })
                    continue
                except Exception as exc:
                    await websocket.send_json({
                        "type": "live_error",
                        "provider": "gemini_live",
                        "message": str(exc)[:300],
                        "fallback_available": True,
                    })
            await websocket.send_json({
                "type": "audio_ack",
                "provider": "fallback",
                "input_audio_bytes": input_audio_bytes,
                "note": "PCM accepted; Gemini Live disabled or unavailable in this runtime.",
            })
            continue
        await websocket.send_json({"type": "error", "message": f"unsupported live message type: {kind}"})
