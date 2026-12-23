from app.ml.section_detector import detect_sections, section_for_span


def test_original_offsets_and_repeated_sections():
    text="Example Candidate\nSKILLS: Python, React\nהשכלה\nB.Sc.\nSkills\nC#"
    sections=detect_sections(text)
    assert [s.type for s in sections]==["header","skills","education","skills"]
    assert "".join(text[s.start_offset:s.end_offset] for s in sections)==text
    assert text[sections[1].content_start_offset:sections[1].end_offset].strip()=="Python, React"
    start=text.index("B.Sc.")
    assert section_for_span(sections,start,start+5)=="education"
    assert section_for_span(sections,0,len(text)) is None


def test_nonheading_sentences_do_not_split():
    text="Skills are important\nExperience using Python"
    s=detect_sections(text)
    assert len(s)==1 and s[0].type=="header"


def test_empty_text():
    assert detect_sections("")==()
