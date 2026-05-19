#!/usr/bin/env bash
set -euo pipefail
BASE=${BASE:-http://127.0.0.1:8000}
curl -fsS "$BASE/api/health" >/tmp/ns_health.json
curl -fsS "$BASE/openapi.json" >/tmp/ns_openapi.json
SID=$(curl -fsS -X POST "$BASE/api/cases/museum_watch/start" | python -c "import sys,json; print(json.load(sys.stdin)['session_id'])")
curl -fsS -X POST "$BASE/api/sessions/$SID/message" -H 'content-type: application/json' -d '{"message":"Где вы были в 21:00?"}' >/tmp/ns_msg.json
curl -fsS -X POST "$BASE/api/sessions/$SID/contradiction" -H 'content-type: application/json' -d '{"explanation":"Он сказал библиотека в 21:00, но камера у витрины показала его в 21:05"}' >/tmp/ns_verdict.json
python - <<'PY'
import json
v=json.load(open('/tmp/ns_verdict.json'))['verdict']
assert v['strength']=='proven_contradiction', v
print('SMOKE PASS', v['strength'], v['classification'])
PY
