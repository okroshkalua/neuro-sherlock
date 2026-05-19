from __future__ import annotations
import re, uuid
from .models import Claim
_SPLIT = re.compile(r'[.!?;\n]+')
_FACT_HINT = re.compile(r'\b(\d{1,2}:\d{2}|был|была|видел|видела|не видел|не была|взял|отдал|слышал|знал|ключ|нож|камера|алиби|деньги|долг|страховк|сервер|доступ)\b', re.I)
def normalize(text: str) -> str:
    return re.sub(r'\s+', ' ', text.strip().lower())
def extract_claims(text: str, speaker: str) -> list[Claim]:
    claims=[]
    for part in _SPLIT.split(text):
        part=part.strip(' —-\t ')
        if len(part) < 4:
            continue
        if _FACT_HINT.search(part) or len(part.split()) >= 4:
            claims.append(Claim(id=str(uuid.uuid4()), speaker=speaker, text=part, normalized=normalize(part)))
    return claims[:6]
