from __future__ import annotations
from .claims import normalize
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

def judge_contradiction(case: CaseBible, claim_texts: list[str], explanation: str) -> Verdict:
    exp = normalize(explanation)
    claims = [normalize(c) for c in claim_texts]
    evidence_hits = _evidence_hits(case, exp)
    if any('библиотек' in c for c in claims) and any('витрин' in c or 'камер' in c for c in claims) and ('библиотек' in exp and 'витрин' in exp):
        return Verdict(classification='self_contradiction', strength='proven_contradiction', confidence=0.88, rationale='В логе есть две несовместимые версии местонахождения.', conflict_claims=claim_texts[:2])
    if evidence_hits and any(k in exp for k in ['камера','витрин','отпечат','лог','чек','запись','ключ-карта']):
        return Verdict(classification='evidence_contradiction', strength='proven_contradiction', confidence=0.91, rationale='Объяснение прямо связывает утверждение подозреваемого с противоречащей уликой.', conflict_claims=claim_texts[-3:], conflict_evidence=evidence_hits)
    if sum(1 for t in _TIME if t in exp) >= 2 and any(k in exp for k in ['невозможно','не мог','одновременно','за 5 минут','за пять минут']):
        return Verdict(classification='temporal_impossibility', strength='proven_contradiction', confidence=0.86, rationale='Указана несовместимость по времени/маршруту.', conflict_claims=claim_texts[-3:], conflict_evidence=evidence_hits)
    if any(w in exp for w in ['мотив','долг','деньги','страхов','ревност','увольнен','шантаж','нужны были']):
        return Verdict(classification='motive_exposure', strength='weak_contradiction', confidence=0.63, rationale='Есть сильный мотив/лид, но это ещё не доказанное фактическое противоречие.', conflict_claims=claim_texts[-3:], conflict_evidence=evidence_hits)
    return Verdict(classification='none', strength='no_contradiction', confidence=0.2, rationale='Не показана пара X vs Y и не привязана конкретная улика/невозможность.')
