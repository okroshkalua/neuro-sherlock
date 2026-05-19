from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import yaml
from .models import CaseBible
CASE_DIR = Path(__file__).resolve().parent.parent / 'cases'
@lru_cache(maxsize=1)
def load_cases() -> dict[str, CaseBible]:
    out: dict[str, CaseBible] = {}
    for path in sorted(CASE_DIR.glob('*.yaml')):
        data = yaml.safe_load(path.read_text(encoding='utf-8'))
        case = CaseBible.model_validate(data)
        if not case.truth or not case.timeline or not case.evidence or not case.allowed_lies:
            raise ValueError(f'case {path} missing guardrails')
        if not case.deny_allow_matrix or any(v not in {'allow','deny'} for v in case.deny_allow_matrix.values()):
            raise ValueError(f'case {path} has invalid deny_allow_matrix')
        out[case.id] = case
    if len(out) < 3:
        raise ValueError('at least 3 cases required')
    return out
def get_case(case_id: str) -> CaseBible:
    found = load_cases()
    if case_id not in found:
        raise KeyError(case_id)
    return found[case_id]
