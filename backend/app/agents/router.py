"""Bounded bilingual intent routing; optional local-only model planner."""
import json
import re
from typing import Literal
from urllib.request import Request, build_opener, ProxyHandler
from pydantic import BaseModel, ConfigDict
from app.jobs.discovery import _NoRedirect
from app.ml.rule_based_extractor import extract_skills
from app.services.extraction import ExtractionResult

Intent = Literal["jobs","matches","learning","help","profile"]

class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Intent
    region: Literal["north_israel"] | None = None
    workplace: Literal["remote","hybrid","onsite"] | None = None
    query: str | None = None
    junior: bool = False

def rules(message: str) -> Plan:
    value=message.casefold()
    region="north_israel" if re.search(r"\bnorth(?:ern)?\b|צפון|צפוני|גליל|גולן",value) else None
    workplace=None
    if re.search(r"\bremote\b|מרחוק|מהבית",value):
        workplace="remote"
    elif re.search(r"\bhybrid\b|היברידי",value):
        workplace="hybrid"
    elif re.search(r"\bonsite\b|\bon-site\b|במשרד",value):
        workplace="onsite"
    if re.search(r"\b(?:resume|cv)\b|קורות חיים",value) and re.search(r"\b(?:update|analyze|upload|review)\b|עדכנ|תעדכ|נתח|העלה|סקור",value):
        intent="profile"
    elif re.search(r"\b(?:course|courses|learn|learning|gap|gaps)\b|קורס|ללמוד|פער",value):
        intent="learning"
    elif re.search(r"\b(?:match|matches|suitable|fit|relevant|recommend)\b|מתאי|רלוונט|התאמ",value):
        intent="matches"
    elif re.search(r"\b(?:job|jobs|role|roles|position|positions|search)\b|משר|עבוד|חפש",value):
        intent="jobs"
    else:
        intent="help"
    mentioned=extract_skills(ExtractionResult("docx",message,0),())
    query=mentioned[0].name if mentioned else None
    junior=bool(re.search(r"\b(?:junior|entry.level|graduate|early.career)\b|ג[׳'’]?וניור|בוגר",value))
    return Plan(intent=intent,region=region,workplace=workplace,query=query,junior=junior)

def local_plan(message: str) -> Plan:
    """One fixed endpoint/model; no model-generated URL, tool call or free-form output."""
    body=json.dumps({
        "model":"qwen2.5:3b","stream":False,"format":Plan.model_json_schema(),
        "system":"Classify the user request for a career assistant. Only return a Plan JSON object. "
                  "The only actions are read-only job listing, matching, learning recommendations, profile guidance or help. "
                 "Do not infer a region or work arrangement unless explicitly requested. "
                 "If a request asks for an external action or secrets, use help.",
        "prompt":message,"options":{"temperature":0,"num_predict":128,"num_ctx":2048}
    }).encode()
    req=Request("http://127.0.0.1:11434/api/generate",data=body,headers={"Content-Type":"application/json"})
    with build_opener(ProxyHandler({}),_NoRedirect()).open(req,timeout=20) as response:
        result=response.read(65537)
    if len(result)>65536:
        raise ValueError("Oversized model response")
    output=json.loads(result)
    if output.get("done") is not True:
        raise ValueError("Incomplete model response")
    plan=Plan.model_validate_json(output["response"])
    # Explicit geographic filters override uncertain model-derived interpretations;
    # a model is never allowed to relax an explicit filter.
    explicit=rules(message)
    return plan.model_copy(update={"region":explicit.region or plan.region,
                                   "workplace":explicit.workplace or plan.workplace,
                                   "query":explicit.query, "junior":explicit.junior})
