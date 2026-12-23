"""Deterministic resume field extraction with original evidence and no invented fields."""
import re
import unicodedata

from app.core.constants import MAX_SKILLS_PER_PROFILE
from app.core.enums import ExtractionMethod, SkillSource
from app.schemas.analysis_result import (
    Certification, Education, Evidence, Experience, Grade, Language, Links,
    PersonalInfo, ProfessionalSummary, Project, Skill,
)
from app.services.extraction import ExtractionResult
from .section_detector import Section, section_for_span
from .skill_taxonomy import ALIASES
from .text_preprocessor import normalize_text

_EMAIL = re.compile(r"(?<![\w@])[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[\w.-]+\.[A-Za-z]{2,}(?![\w@])")
_URL = re.compile(r"https?://[^\s<>]+", re.I)
_PHONE = re.compile(r"(?<![\w\d])(?:\+\d{1,3}[ .-]?)?(?:\(?0?\d{1,3}\)?[ .-]?)?\d(?:[ .-]?\d){7,12}(?![\w\d])")
_DATE = r"(?:19|20)\d{2}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?"
_YEARS = re.compile(rf"(?<!\d)({_DATE})(?:\s*[-–—]\s*({_DATE}|present|current|היום))?(?!\d)", re.I)
_TITLE = re.compile(r"(?i)^(?:job title|title|role|תפקיד)\s*:\s*(.+)$")
_PROFESSION = re.compile(r"(?i)\b(?:engineer|developer|researcher|analyst|scientist|designer)\b|מהנדס|מפתח|חוקר|אנליסט")
_DEGREES = re.compile(r"\b(?:B\.?\s*Sc\.?|M\.?\s*Sc\.?|Ph\.?\s*D\.?|B\.?\s*A\.?|M\.?\s*A\.?)\b|תואר\s+(?:ראשון|שני|שלישי)",re.I)


def _is_word(c: str) -> bool:
    return bool(c) and (unicodedata.category(c)[0] in {"L", "N", "M"} or unicodedata.category(c) == "Pc")


def _extends(text: str, index: int, direction: int) -> bool:
    if not 0 <= index < len(text):
        return False
    c=text[index]
    if _is_word(c) or c in {"+","#","@"}:
        return True
    return c=="." and 0<=index+direction<len(text) and _is_word(text[index+direction])


def evidence_for(result: ExtractionResult, sections: tuple[Section,...], start:int, end:int) -> Evidence:
    page=result.get_page_for_span(start,end)
    return Evidence(text=result.text[start:end], section=section_for_span(sections,start,end),
        page=page.page_number if page else None,start_offset=start,end_offset=end)


def extract_skills(result: ExtractionResult, sections: tuple[Section,...]) -> list[Skill]:
    """Match explicit technical terms on each page, longest overlapping alias first."""
    candidates=[]
    source_units=[(p.text,p.start_offset) for p in result.pages] or [(result.text,0)]
    urls=[(m.start(),m.end()) for pattern in (_URL,_EMAIL) for m in pattern.finditer(result.text)]
    for text,offset in source_units:
        normalized=normalize_text(text,source_offset=offset)
        for alias,skill in ALIASES.items():
            cursor=0
            while (i:=normalized.text.find(alias,cursor))!=-1:
                end=i+len(alias);cursor=i+1
                if _extends(normalized.text,i-1,-1) or _extends(normalized.text,end,1):
                    continue
                a,b=normalized.original_span(i,end)
                if any(a<y and x<b for x,y in urls):
                    continue
                section=section_for_span(sections,a,b)
                # A product's live/network communication is not evidence of
                # the candidate's interpersonal communication skill.
                if skill.normalized_name=="communication" and section!="skills":
                    before=normalized.text[max(0,i-60):i]
                    if re.search(r"\b(?:live|real[- ]time|network|interprocess|socket|serial|wireless|client[- ]server|machine[- ]to[- ]machine)\s+$",before):
                        continue
                if alias in {"go","c","ts","js","ml","ai"} and section not in {"skills","projects"}:
                    if alias=="go" and result.text[a:b]!="Go":continue
                    if alias!="go" and not result.text[a:b].isupper():continue
                candidates.append((a,b,skill))
    candidates.sort(key=lambda item: (item[0],-(item[1]-item[0]),item[2].normalized_name))
    found={};last_end=-1
    for start,end,definition in candidates:
        if start<last_end:continue
        last_end=end
        if definition.normalized_name not in found:
            if len(found)>=MAX_SKILLS_PER_PROFILE:continue
            found[definition.normalized_name]=(definition,[])
        evidences=found[definition.normalized_name][1]
        if len(evidences)<20:
            evidences.append(evidence_for(result,sections,start,end))
    return [Skill(name=d.name,normalized_name=d.normalized_name,category=d.category,
        source=SkillSource.EXPLICIT,extraction_method=ExtractionMethod.RULE_BASED,evidence=e)
        for d,e in found.values()]


def extract_personal_info(text: str, sections: tuple[Section,...]) -> PersonalInfo:
    email=_EMAIL.search(text)
    phone=None
    for match in _PHONE.finditer(text):
        candidate=match.group().strip()
        if 8<=sum(c.isdigit() for c in candidate)<=15 and not _YEARS.fullmatch(candidate):
            phone=candidate;break
    location=re.search(r"(?im)^\s*(?:location|residence|city|מקום מגורים|מיקום)\s*:\s*([^\n]+)",text)
    links=Links()
    for match in _URL.finditer(text):
        url=match.group().rstrip(".,);")
        if len(url)>512:continue
        if "linkedin.com/" in url.lower() and links.linkedin is None:links.linkedin=url
        elif "github.com/" in url.lower() and links.github is None:links.github=url
        elif links.portfolio is None:links.portfolio=url
    full_name=None
    header=next((s for s in sections if s.type=="header"),None)
    if header:
        lines=text[header.start_offset:header.end_offset].splitlines()
        if lines:
            candidate=lines[0].strip()
            if 2<=len(candidate.split())<=5 and len(candidate)<=100 and all(
                c.isalpha() or c in " '-." for c in candidate
            ) and not re.search(r"engineer|developer|researcher|resume|curriculum|מהנדס|מפתח|קורות חיים",candidate,re.I):
                if all(w[0].isupper() or any("\u05d0"<=c<="\u05ea" for c in w) for w in candidate.split()):
                    full_name=candidate
    return PersonalInfo(full_name=full_name,email=email.group() if email and len(email.group()) <= 512 else None,
        phone=phone,location=location.group(1).strip()[:512] if location else None,links=links)


def _lines(result: ExtractionResult, sections, kind):
    for s in sections:
        if s.type!=kind:continue
        cursor=s.content_start_offset
        for raw in result.text[cursor:s.end_offset].splitlines(keepends=True):
            value=raw.strip()
            if value and len(value) <= 2000:
                start=cursor+len(raw)-len(raw.lstrip())
                end=start+len(value)
                # Do not create evidence spanning PDF page separators.
                if not result.pages or result.get_page_for_span(start,end):
                    yield value, evidence_for(result,sections,start,end)
            cursor+=len(raw)


def _dates(text):
    match=_YEARS.search(text)
    if not match:return {}
    start,end=match.groups()
    return {"start_date":start,"end_date":end if end and end[0].isdigit() else None}


def extract_summary(result,sections):
    lines=[line for line,_ in _lines(result,sections,"professional_summary")]
    titles=[]
    for section in sections:
        if section.type not in {"header","professional_summary"}:
            continue
        for line in result.text[section.content_start_offset:section.end_offset].splitlines():
            line=line.strip()
            match=_TITLE.match(line)
            if match:
                titles.append(match[1][:512])
            elif section.type=="header" and len(line)<=100 and len(line.split())<=8 and _PROFESSION.search(line):
                titles.append(line)
    return ProfessionalSummary(text="\n".join(lines)[:10000] or None,job_titles=list(dict.fromkeys(titles))[:50])


def extract_education(result,sections):
    values=[]
    for line,ev in _lines(result,sections,"education"):
        degree=_DEGREES.search(line)
        if not degree:continue
        left=line[:degree.start()].strip(" —–-:|,")
        right=re.split(r"\s*[|—–]\s*|\s+\(?GPA\b|\b(?:19|20)\d{2}\b",line[degree.end():],maxsplit=1,flags=re.I)[0].strip(" .:—–-|,")
        grade_match=re.search(r"\bGPA\s*:?\s*(\d+(?:\.\d+)?)(?:\s*/\s*(\d+(?:\.\d+)?))?",line,re.I)
        grade=Grade(value=float(grade_match[1]),scale=float(grade_match[2]) if grade_match[2] else None) if grade_match else None
        values.append(Education(institution=left[:512] or None,degree=degree.group().strip(),
            field_of_study=right[:512] or None,grade=grade,evidence=[ev],
            is_ongoing=True if re.search(r"\b(?:present|current|ongoing)\b|היום|בתהליך",line,re.I) else None,**_dates(line)))
    return values[:100]


def _skill_keys(skills,evidence):
    # Only attach skills literally found within the record's own evidence.
    return [skill.normalized_name for skill in skills if any(
        line.start_offset<=ev.start_offset<ev.end_offset<=line.end_offset
        for line in evidence for ev in skill.evidence
    )]


_PROJECT_ACTION = re.compile(
    r"^(?:co[- ]developed|built|created|developed|implemented|designed|deployed|enabled|"
    r"integrated|analyzed|analysed|modeled|modelled|reduced|improved|wrote|tested|"
    r"served|led|achieved|reached|maintained|פיתחתי|בניתי|מימשתי|יצרתי|ניתחתי|הטמעתי)\b",
    re.I,
)


def extract_projects(result,sections):
    projects=[]
    title_indent=0
    for line,ev in _lines(result,sections,"projects"):
        labeled=re.match(r"(?i)^(description|technologies|tech stack|role|url|תיאור|טכנולוגיות|תפקיד|קישור)\s*:\s*(.+)$",line)
        if projects and labeled:
            p=projects[-1]
            label,value=labeled.groups()
            label=label.casefold()
            if label in {"role","תפקיד"}:p.role=value[:512]
            elif label in {"url","קישור"}:
                if _URL.fullmatch(value):p.url=value[:512]
            elif label in {"description","תיאור"}:p.description=value[:10000]
            if len(p.evidence)<20:p.evidence.append(ev)
        else:
            # Preserve the original indentation from the evidence offset. PDF
            # layouts often omit bullet glyphs while still indenting descriptions.
            line_start=result.text.rfind("\n",0,ev.start_offset)+1
            prefix=result.text[line_start:ev.start_offset]
            indent=len(prefix.expandtabs(4)) if not prefix.strip() else 0
            body=bool(projects) and (
                line.startswith(("•","-","*"))
                or indent>=title_indent+2
                or (len(line)>=30 and bool(_PROJECT_ACTION.match(line)))
                or (projects[-1].description is not None and
                    ((line[0].islower() and (len(line)>=60 or line.endswith((".",",",";")))) or (line[0].isdigit() and line.endswith("."))))
                or len(line)>150
            )
            if body:
                p=projects[-1]
                p.description=((p.description or "")+"\n"+line.lstrip("•-* ").strip()).strip()[:10000]
                if len(p.evidence)<20:p.evidence.append(ev)
            elif len(line)<=150 and len(projects)<100:
                projects.append(Project(name=line,evidence=[ev]))
                title_indent=indent
    if projects:
        skills=extract_skills(result,sections)
        for project in projects:
            project.technologies=_skill_keys(skills,project.evidence)
    return projects


def extract_experience(result,sections):
    records=[]
    for section_type in ("experience","volunteering"):
        for line,ev in _lines(result,sections,section_type):
            role_sep=re.match(r"(.+?)\s+(?:at|ב־|ב-)\s+(.+)",line,re.I)
            if role_sep and len(records)<100:
                company=_YEARS.split(role_sep[2],maxsplit=1)[0].strip(" |—–-,:")
                records.append(Experience(job_title=role_sep[1][:512],company=company[:512] or None,
                    employment_type="volunteer" if section_type=="volunteering" else None,
                    is_current=True if re.search(r"\b(?:present|current)\b|היום",line,re.I) else None,
                    evidence=[ev],**_dates(line)))
            elif records and line.startswith(("•","-","*")):
                if len(records[-1].description)<100:
                    records[-1].description.append(line)
                    if len(records[-1].evidence)<20:records[-1].evidence.append(ev)
            elif len(records)<100:
                records.append(Experience(description=[line],evidence=[ev],**_dates(line)))
    if records:
        skills=extract_skills(result,sections)
        for record in records:
            record.skills=_skill_keys(skills,record.evidence)
    return records


_LANGUAGE_NAMES={"English":("en","english","אנגלית"),"Hebrew":("he","hebrew","עברית"),
                 "Arabic":("ar","arabic","ערבית"),"French":("fr","french","צרפתית"),
                 "Russian":("ru","russian","רוסית"),"Spanish":("es","spanish","ספרדית")}
def extract_languages(result,sections):
    found={}
    for line,ev in _lines(result,sections,"languages"):
        for part in re.split(r"[|;]",line):
            low=part.casefold()
            for name,(code,*aliases) in _LANGUAGE_NAMES.items():
                if name in found or not any(re.search(r"(?<!\w)"+re.escape(alias)+r"(?!\w)",low) for alias in aliases):continue
                level=next((label for label,terms in [
                    ("native",("native","mother tongue","first language","שפת אם")),
                    ("fluent",("fluent","שוטפת")),("advanced",("advanced","proficient","c1","c2","מתקדמת")),
                    ("intermediate",("intermediate","b1","b2","בינונית")),("basic",("basic","a1","a2","בסיסית"))
                ] if any(term in low for term in terms)),None)
                found[name]=Language(name=name,language_code=code,proficiency=level,evidence=[ev])
    return list(found.values())


def extract_certifications(result,sections):
    return [Certification(name=line[:512],evidence=[ev]) for line,ev in _lines(result,sections,"certifications")][:100]
