"""Conservative evidence snippets; do not convert ambiguous mentions into hard requirements."""
import re
from pydantic import BaseModel

class RequirementSignals(BaseModel):
    experience_mentions: list[str]
    education_mentions: list[str]

_EXPERIENCE=re.compile(r"(?i)(?:\b(?:at least|min(?:imum)?\.?\s+of)?\s*\d{1,2}(?:\s*[-–]\s*\d{1,2})?\s*\+?\s+years?\s+(?:of\s+)?(?:professional\s+|relevant\s+|software\s+|commercial\s+)?experience\b|(?:לפחות\s+)?\d{1,2}(?:\s*[-–]\s*\d{1,2})?\s*\+?\s+שנ(?:ות|ים)\s+ניסיון)")
_EDUCATION=re.compile(r"(?i)\b(?:bachelor(?:'s|’s)?\s+degree|master(?:'s|’s)?\s+degree|B\.?Sc\.?|M\.?Sc\.?|Ph\.?D\.?)\b|תואר\s+(?:ראשון|שני|שלישי)")

def requirement_signals(description:str)->RequirementSignals:
    def extract(pattern):
        return list(dict.fromkeys(m.group().strip() for m in pattern.finditer(description)))[:20]
    return RequirementSignals(experience_mentions=extract(_EXPERIENCE),education_mentions=extract(_EDUCATION))
