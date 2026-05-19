from __future__ import annotations
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field
VerdictClass = Literal['self_contradiction','evidence_contradiction','temporal_impossibility','motive_exposure','none']
VerdictStrength = Literal['proven_contradiction','weak_contradiction','no_contradiction']
class Evidence(BaseModel):
    id: str
    title: str
    content: str
    timestamp: str | None = None
class CaseBible(BaseModel):
    id: str
    title: str
    summary: str
    truth: str
    timeline: list[str]
    evidence: list[Evidence]
    allowed_lies: list[str]
    deny_allow_matrix: dict[str, Literal['allow','deny']]
    suspect_profile: str
    opening_statement: str
    contradiction_rules: dict[str, list[str]] = Field(default_factory=dict)
class Claim(BaseModel):
    id: str
    speaker: str
    text: str
    normalized: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
class MessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
class ContradictionIn(BaseModel):
    explanation: str = Field(min_length=3, max_length=3000)
class Verdict(BaseModel):
    classification: VerdictClass
    strength: VerdictStrength
    confidence: float
    rationale: str
    conflict_claims: list[str] = Field(default_factory=list)
    conflict_evidence: list[str] = Field(default_factory=list)
class GameSession(BaseModel):
    id: str
    case_id: str
    messages: list[dict] = Field(default_factory=list)
    claim_log: list[Claim] = Field(default_factory=list)
    verdicts: list[Verdict] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
