from app.ml.rule_based_extractor import (
    extract_skills, extract_personal_info, extract_education, extract_languages,
    extract_projects, extract_summary,
)
from app.ml.section_detector import detect_sections
from app.services.extraction import ExtractionResult, ExtractedPage


def test_explicit_skill_boundaries_and_evidence():
    text="SKILLS\nJavaScript Java C++ C# Node.js Python\nhttps://github.com/python\nכישורים: פייתון"
    result=ExtractionResult("docx",text,0)
    sections=detect_sections(text)
    skills=extract_skills(result,sections)
    keys={s.normalized_name:s for s in skills}
    assert set(keys)=={"javascript","java","c++","c#","node.js","python"}
    assert len(keys["python"].evidence)==2
    for s in skills:
        for e in s.evidence:
            assert result.text[e.start_offset:e.end_offset]==e.text


def test_no_matching_across_pdf_pages():
    text="Machine\n\nLearning"
    result=ExtractionResult("pdf",text,0,2,(ExtractedPage(1,"Machine",0,7),ExtractedPage(2,"Learning",9,17)))
    assert not extract_skills(result,detect_sections(text))


def test_structured_fields_no_inventions():
    text="Example Candidate\ncandidate@example.org\n+972 501234567\nPROFILE\nRecent graduate\nEDUCATION\nExample College — B.Sc. Software Engineering 2021-2026 GPA: 85/100\nPROJECTS\nProject Alpha\n• Developed a tool\nLANGUAGES\nHebrew: Native | English: Fluent"
    result=ExtractionResult("docx",text,0)
    s=detect_sections(text)
    p=extract_personal_info(text,s)
    assert p.full_name=="Example Candidate" and p.email=="candidate@example.org" and p.location is None
    assert p.phone=="+972 501234567"
    assert extract_summary(result,s).text=="Recent graduate"
    edu=extract_education(result,s)[0]
    assert edu.start_date=="2021" and edu.end_date=="2026" and edu.grade.value==85
    assert extract_projects(result,s)[0].description=="Developed a tool"
    assert {l.language_code:l.proficiency for l in extract_languages(result,s)}=={"he":"native","en":"fluent"}


def test_experience_contacts_and_ambiguous_aliases(monkeypatch):
    from app.ml.rule_based_extractor import extract_experience,extract_certifications
    from app.ml import rule_based_extractor
    text=("example lower\nLocation: Haifa\nhttps://linkedin.com/in/sample\n"
          "https://github.com/sample\nhttps://example.org\nhttps://example.org/"+"x"*520+"\n"
          "I go home and use lowercase js.\nSkills: REST APIs Python Python\n"
          "Experience\nDeveloper at Example Company 2022-2024\n"
          "- Implemented a tool\nOther responsibilities\n\nEducation\nUnspecified institution\n"
          "Projects\n"+"A"*151+"\nCertifications\nTraining Certificate")
    result=ExtractionResult("docx",text,0)
    sections=detect_sections(text)
    p=extract_personal_info(text,sections)
    assert p.full_name is None and p.location=="Haifa"
    assert p.links.linkedin.endswith("sample") and p.links.github.endswith("sample")
    assert p.links.portfolio=="https://example.org"
    experience=extract_experience(result,sections)
    assert experience[0].job_title=="Developer"
    assert experience[0].description==["- Implemented a tool"]
    assert experience[1].description==["Other responsibilities"]
    assert extract_education(result,sections)==[]
    assert extract_projects(result,sections)==[]
    assert extract_certifications(result,sections)[0].name=="Training Certificate"
    monkeypatch.setattr(rule_based_extractor,"MAX_SKILLS_PER_PROFILE",1)
    assert len(extract_skills(result,sections))==1

def test_many_occurrences_cap_evidence():
    text="Skills: "+"Python, "*30
    result=ExtractionResult("docx",text,0)
    assert len(extract_skills(result,detect_sections(text))[0].evidence)==20


def test_date_precision_and_record_specific_technology():
    from app.ml.rule_based_extractor import extract_experience
    text=("Example Candidate\nJunior Software Engineer\nPROFILE\nTitle: Python Developer\n"
          "EDUCATION\nExample College BSc Software Engineering 2022-09 – present\n"
          "EXPERIENCE\nDeveloper at Example Company 2024-01-15 – 2025-06\n"
          "- Built Python software with Flask\nPROJECTS\nProject Alpha\n"
          "Role: Backend Developer\nTechnologies: React, PostgreSQL\n"
          "URL: https://example.org/project\nDescription: A sample application")
    result=ExtractionResult("docx",text,0)
    sections=detect_sections(text)
    summary=extract_summary(result,sections)
    assert summary.job_titles==["Junior Software Engineer","Python Developer"]
    edu=extract_education(result,sections)[0]
    assert edu.start_date=="2022-09" and edu.end_date is None and edu.is_ongoing
    experience=extract_experience(result,sections)[0]
    assert experience.company=="Example Company" and experience.start_date=="2024-01-15" and experience.end_date=="2025-06"
    assert experience.skills==["python","flask"]
    project=extract_projects(result,sections)[0]
    assert project.role=="Backend Developer" and project.url=="https://example.org/project"
    assert project.technologies==["react","postgresql"]

def test_indented_pdf_project_descriptions_keep_title_boundaries():
    text=("PROJECTS\n"
          " Project Aurora\n"
          "    Developed a Python service using Flask and PostgreSQL.\n"
          "     with reliable error handling.\n"
          " Project Birch\n"
          "    Integrated React and Vite for browser rendering.\n"
          "    99% uptime in synthetic test.\n"
          "LANGUAGES\nEnglish: Fluent")
    page=ExtractedPage(1,text,0,len(text))
    result=ExtractionResult("pdf",text,0,1,(page,))
    projects=extract_projects(result,detect_sections(text))
    assert [p.name for p in projects]==["Project Aurora","Project Birch"]
    assert projects[0].technologies==["python","flask","postgresql"]
    assert projects[1].technologies==["react","vite"]
    assert "reliable error handling" in projects[0].description
    assert "99% uptime" in projects[1].description
    for project in projects:
        for ev in project.evidence:
            assert ev.page==1 and text[ev.start_offset:ev.end_offset]==ev.text


def test_unbulleted_action_sentence_is_not_a_project_title():
    text=("Projects\nInventory Manager\nImplemented a Python service backed by PostgreSQL.\n"
          "Dashboard\nBuilt a React frontend with Vite for fast local development.")
    result=ExtractionResult("docx",text,0)
    projects=extract_projects(result,detect_sections(text))
    assert [p.name for p in projects]==["Inventory Manager","Dashboard"]
    assert all(p.description for p in projects)

def test_technical_communication_is_not_interpersonal_skill():
    text=("Projects\nWeb application\nIntegrated WebSockets for live communication.\n"
          "Implemented real-time communication.\nSkills\nCommunication")
    result=ExtractionResult("docx",text,0)
    skills={s.normalized_name:s for s in extract_skills(result,detect_sections(text))}
    assert "websockets" in skills
    assert len(skills["communication"].evidence)==1
    assert skills["communication"].evidence[0].section=="skills"
