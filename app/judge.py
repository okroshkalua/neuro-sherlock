from __future__ import annotations
import json
import re
from pydantic import ValidationError
from .claims import normalize
from .llm import gemini
from .models import CaseBible, Verdict
_TIME = ['21:00','21:05','21:10','22:00','23:30','08:15','08:40']
_STOP = {'в','во','на','у','и','а','но','что','это','для','по','под','его','её','ее','из','от','до','за','с','со','к','ко','он','она','они','марина','антон','илья'}

def _tokens(text: str) -> set[str]:
    return {t for t in normalize(text).replace(':', ' ').replace(',', ' ').replace('.', ' ').split() if len(t) >= 4 and t not in _STOP}

def _evidence_hits(case: CaseBible, exp: str) -> list[str]:
    hits=[]
    exp_tokens=_tokens(exp)
    for e in case.evidence:
        title_tokens=_tokens(e.title)
        content_tokens=_tokens(e.content)
        title_overlap=len(title_tokens & exp_tokens)
        content_overlap=len(content_tokens & exp_tokens)
        if e.id in exp or (e.timestamp and e.timestamp in exp) or title_overlap >= 1 or content_overlap >= 2:
            hits.append(e.id)
    return hits

def _rule_judge(case: CaseBible, claim_texts: list[str], explanation: str) -> Verdict:
    exp = normalize(explanation)
    claims = [normalize(c) for c in claim_texts]
    evidence_hits = _evidence_hits(case, exp)
    if any('библиотек' in c for c in claims) and any('витрин' in c or 'камер' in c for c in claims) and ('библиотек' in exp and 'витрин' in exp):
        return Verdict(classification='self_contradiction', strength='proven_contradiction', confidence=0.88, rationale='В логе есть две несовместимые версии местонахождения.', conflict_claims=claim_texts[:2])
    if evidence_hits and any(k in exp for k in ['камера','витрин','отпечат','лог','чек','запись','ключ-карта','терминал','карта']):
        return Verdict(classification='evidence_contradiction', strength='proven_contradiction', confidence=0.91, rationale='Объяснение прямо связывает утверждение подозреваемого с противоречащей уликой.', conflict_claims=claim_texts[-3:], conflict_evidence=evidence_hits)
    if sum(1 for t in _TIME if t in exp) >= 2 and any(k in exp for k in ['невозможно','не мог','одновременно','за 5 минут','за пять минут']):
        return Verdict(classification='temporal_impossibility', strength='proven_contradiction', confidence=0.86, rationale='Указана несовместимость по времени/маршруту.', conflict_claims=claim_texts[-3:], conflict_evidence=evidence_hits)
    if any(w in exp for w in ['мотив','долг','деньги','страхов','ревност','увольнен','шантаж','нужны были']):
        return Verdict(classification='motive_exposure', strength='weak_contradiction', confidence=0.63, rationale='Есть сильный мотив/лид, но это ещё не доказанное фактическое противоречие.', conflict_claims=claim_texts[-3:], conflict_evidence=evidence_hits)
    return Verdict(classification='none', strength='no_contradiction', confidence=0.2, rationale='Не показана пара X vs Y и не привязана конкретная улика/невозможность.')

def _json_object(text: str) -> dict:
    raw = text.strip()
    raw = re.sub(r'^```(?:json)?\s*', '', raw, flags=re.I).strip()
    raw = re.sub(r'\s*```$', '', raw).strip()
    if not raw.startswith('{'):
        start, end = raw.find('{'), raw.rfind('}')
        if start >= 0 and end > start:
            raw = raw[start:end + 1]
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError('judge JSON is not object')
    return data

def _llm_judge(case: CaseBible, claim_texts: list[str], explanation: str) -> Verdict:
    schema = {
        'classification': 'self_contradiction|evidence_contradiction|temporal_impossibility|motive_exposure|none',
        'strength': 'proven_contradiction|weak_contradiction|no_contradiction',
        'confidence': 'number 0..1',
        'rationale': 'short Russian explanation',
        'conflict_claims': ['exact claim strings from claim_log only'],
        'conflict_evidence': ['evidence ids from Case Bible only'],
    }
    prompt = f'''Ты внешний Contradiction Judge в игре Нейро-Шерлок. Ты НЕ подозреваемый.
Суди только по Case Bible, evidence и claim_log. Не придумывай факты вне Case Bible.
Верни только JSON без markdown.

Case Bible:
truth: {case.truth}
timeline: {case.timeline}
evidence: {[e.model_dump() for e in case.evidence]}
allowed_lies: {case.allowed_lies}
deny_allow_matrix: {case.deny_allow_matrix}

claim_log: {claim_texts}
player_explanation: {explanation}

Классы:
- self_contradiction: два утверждения suspect несовместимы между собой.
- evidence_contradiction: утверждение suspect противоречит улике.
- temporal_impossibility: время/маршрут физически невозможны.
- motive_exposure: мотив/сильная зацепка, но не доказанное противоречие.
- none: нет доказанной пары X vs Y.

Strength:
- proven_contradiction только для доказанного self/evidence/temporal.
- weak_contradiction для motive_exposure или слабой связи.
- no_contradiction если объяснение не доказывает конфликт.

JSON schema: {schema}'''
    verdict = Verdict.model_validate(_json_object(gemini.generate(prompt)))
    valid_eids = {e.id for e in case.evidence}
    verdict.conflict_evidence = [eid for eid in verdict.conflict_evidence if eid in valid_eids]
    valid_claims = set(claim_texts)
    verdict.conflict_claims = [c for c in verdict.conflict_claims if c in valid_claims or normalize(c) in {normalize(x) for x in claim_texts}]
    verdict.confidence = max(0.0, min(1.0, float(verdict.confidence)))
    return verdict

def judge_contradiction_with_source(case: CaseBible, claim_texts: list[str], explanation: str) -> tuple[Verdict, str]:
    if gemini.enabled:
        try:
            return _llm_judge(case, claim_texts, explanation), 'gemini'
        except (json.JSONDecodeError, ValidationError, ValueError, RuntimeError, Exception):
            pass
    return _rule_judge(case, claim_texts, explanation), 'fallback'

def judge_contradiction(case: CaseBible, claim_texts: list[str], explanation: str) -> Verdict:
    return judge_contradiction_with_source(case, claim_texts, explanation)[0]
