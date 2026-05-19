from __future__ import annotations
import time, uuid
from collections import Counter
from pathlib import Path
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .cases import load_cases, get_case
from .claims import extract_claims
from .judge import judge_contradiction_with_source
from . import live as live_module
from .logging_middleware import RequestLogMiddleware
from .models import ContradictionIn, GameSession, MessageIn
from .suspect import suspect_reply
from .llm import DEFAULT_MODEL, LIVE_MODEL, gemini
app = FastAPI(title='Нейро-Шерлок API', version='0.1.0')
app.add_middleware(RequestLogMiddleware)
FRONT = Path(__file__).resolve().parent.parent / 'frontend'
app.mount('/static', StaticFiles(directory=str(FRONT)), name='static')
SESSIONS: dict[str, GameSession] = {}
METRICS = {'suspect_ms': [], 'judge_ms': [], 'verdicts': Counter()}
@app.get('/')
def index(): return FileResponse(FRONT / 'index.html')
@app.get('/api/health')
def health(): return {'status':'ok','cases':len(load_cases()),'gemini_configured':gemini.enabled,'model':gemini.model or DEFAULT_MODEL,'live_model':LIVE_MODEL}
@app.get('/api/live/capabilities')
def live_caps(): return live_module.live_capabilities()
@app.get('/api/cases')
def cases_list(): return {'cases':[{'id':c.id,'title':c.title,'summary':c.summary} for c in load_cases().values()]}
@app.get('/api/cases/{case_id}')
def case_detail(case_id: str):
    try: c=get_case(case_id)
    except KeyError: raise HTTPException(404, 'case not found')
    data=c.model_dump(); data.pop('truth', None); return data
@app.post('/api/cases/{case_id}/start')
def start_case(case_id: str):
    try: c=get_case(case_id)
    except KeyError: raise HTTPException(404, 'case not found')
    sid=str(uuid.uuid4()); s=GameSession(id=sid, case_id=case_id)
    s.messages.append({'role':'suspect','content':c.opening_statement})
    s.claim_log.extend(extract_claims(c.opening_statement, 'suspect'))
    SESSIONS[sid]=s
    return {'session_id':sid,'case':{'id':c.id,'title':c.title,'summary':c.summary},'suspect_reply':c.opening_statement,'claim_log':[x.model_dump(mode='json') for x in s.claim_log]}
@app.post('/api/sessions/{session_id}/message')
def message(session_id: str, body: MessageIn):
    s=SESSIONS.get(session_id)
    if not s: raise HTTPException(404, 'session not found')
    c=get_case(s.case_id); s.messages.append({'role':'player','content':body.message})
    t=time.perf_counter(); reply, source = suspect_reply(c, s, body.message); METRICS['suspect_ms'].append((time.perf_counter()-t)*1000)
    s.messages.append({'role':'suspect','content':reply,'source':source}); s.claim_log.extend(extract_claims(reply, 'suspect'))
    return {'session_id':session_id,'suspect_reply':reply,'source':source,'claim_log':[x.model_dump(mode='json') for x in s.claim_log]}
@app.post('/api/sessions/{session_id}/contradiction')
def contradiction(session_id: str, body: ContradictionIn):
    s=SESSIONS.get(session_id)
    if not s: raise HTTPException(404, 'session not found')
    c=get_case(s.case_id); t=time.perf_counter(); verdict, judge_source=judge_contradiction_with_source(c, [x.text for x in s.claim_log], body.explanation)
    METRICS['judge_ms'].append((time.perf_counter()-t)*1000); METRICS['verdicts'][verdict.strength]+=1; s.verdicts.append(verdict)
    conflicts = [{'type':'claim','text':x} for x in verdict.conflict_claims] + [
        {'type':'evidence','id':e.id,'title':e.title,'text':e.content}
        for e in c.evidence if e.id in verdict.conflict_evidence
    ]
    return {'session_id':session_id,'verdict':verdict.model_dump(),'judge_source':judge_source,'conflicts':conflicts}
@app.get('/api/sessions/{session_id}/verdict')
def last_verdict(session_id: str):
    s=SESSIONS.get(session_id)
    if not s: raise HTTPException(404, 'session not found')
    return {'session_id':session_id,'verdict':s.verdicts[-1].model_dump() if s.verdicts else None}
@app.get('/api/metrics')
def metrics():
    avg=lambda xs: round(sum(xs)/len(xs),2) if xs else 0
    return {'verdict_counts':dict(METRICS['verdicts']),'avg_suspect_latency_ms':avg(METRICS['suspect_ms']),'avg_judge_latency_ms':avg(METRICS['judge_ms']),'sessions':len(SESSIONS)}

@app.websocket('/api/live/{session_id}')
async def live_ws(websocket: WebSocket, session_id: str):
    s=SESSIONS.get(session_id)
    if not s:
        await websocket.accept(); await websocket.send_json({'type':'error','message':'session not found'}); await websocket.close(code=4404); return
    c=get_case(s.case_id)
    def on_text(text: str):
        s.messages.append({'role':'player','content':text,'transport':'live'})
        t=time.perf_counter()
        old_enabled=gemini.enabled
        if not live_module.gemini_live_configured(): gemini.enabled=False
        try:
            reply, source=suspect_reply(c, s, text)
        finally:
            gemini.enabled=old_enabled
        METRICS['suspect_ms'].append((time.perf_counter()-t)*1000)
        s.messages.append({'role':'suspect','content':reply,'source':source,'transport':'live'}); s.claim_log.extend(extract_claims(reply, 'suspect'))
        return reply, source
    try:
        await live_module.handle_live_socket(websocket, session_id=session_id, on_text=on_text)
    except WebSocketDisconnect:
        return
