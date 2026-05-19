# Нейро-Шерлок

Production-like MVP игры-допроса: игрок допрашивает подозреваемого, фиксируются claims, внешний Judge оценивает противоречие.

## Запуск за 3–5 команд

```bash
cp .env.example .env
# заполните GEMINI_API_KEY в .env, секреты не коммитить
python -m venv .venv && source .venv/bin/activate
pip install -e '.[test]'
uvicorn app.main:app --reload --port 8000
```

UI: http://127.0.0.1:8000

Docker:
```bash
cp .env.example .env
docker compose up --build
```

## API цикл

```bash
curl -s http://127.0.0.1:8000/api/health
curl -s -X POST http://127.0.0.1:8000/api/cases/museum_watch/start
SID=$(curl -s -X POST http://127.0.0.1:8000/api/cases/museum_watch/start | python -c "import sys,json; print(json.load(sys.stdin)['session_id'])")
curl -s -X POST http://127.0.0.1:8000/api/sessions/$SID/message -H 'content-type: application/json' -d '{"message":"Где вы были в 21:00?"}'
curl -s -X POST http://127.0.0.1:8000/api/sessions/$SID/contradiction -H 'content-type: application/json' -d '{"explanation":"Он сказал библиотека в 21:00, но камера у витрины показала его в 21:05"}'
curl -s http://127.0.0.1:8000/api/live/capabilities
```

Live WebSocket contract:
```json
{"type":"text","text":"Где вы были в 21:00?"}
{"type":"audio_chunk","audio_base64":"<pcm16-base64>"}
```

## Архитектура

- Case Bible: `cases/*.yaml`, truth/timeline/evidence/allowed_lies/deny_allow_matrix.
- Suspect Agent: `app/suspect.py`, Gemini через env, fallback без секрета для локального демо.
- Claim Logger: `app/claims.py`, структурирует утверждения подозреваемого.
- Contradiction Judge: `app/judge.py`, отдельный Gemini LLM Judge с JSON verdict schema; rule-based fallback включается только если Gemini недоступен/сломался.
- Noir Frontend: `frontend/index.html`, `frontend/style.css`, `frontend/app.js`.
- Assets: `frontend/assets/textures/black-paper.png` downloaded from Transparent Textures, custom SVG sprites in `frontend/assets/sprites/`.
- Case-specific sprite sheets: `museum_watch-sheet.svg`, `clinic_poison-sheet.svg`, `server_room-sheet.svg`; each has `neutral/nervous/angry` frames.
- Gemini Live voice transport: `/api/live/capabilities` + WebSocket `/api/live/{session_id}`. Browser sends PCM16 `audio/pcm;rate=16000`; backend proxies to Gemini Live when env is configured, otherwise returns safe fallback acknowledgements without exposing secrets.

## UI/UX

- Анимированное стартовое меню в нуар-стиле.
- Выбор кейса до старта расследования.
- Настройки голоса: выбор микрофона, проверка микрофона через `getUserMedia`, meter, громкость.
- Комната допроса: дверь/выход, дневник дела, персонаж перед столом, лампа, история чата, кнопки `Говорить`, `Live API`, `Отправить`, `Поймал на лжи`, панель `Дела`.
- Блокнот справа: открывается по hover/click, заметки сохраняются в `localStorage`.
- Спрайт подозреваемого меняет эмоции: neutral/nervous/angry по вопросу и verdict.

## Verdict taxonomy

- `proven_contradiction`: self/evidence/temporal.
- `weak_contradiction`: motive exposure / strong lead.
- `no_contradiction`: нет доказанной пары X vs Y.

## Тесты

```bash
pytest -q
```
