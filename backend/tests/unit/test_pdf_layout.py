import pymupdf

from app.services.extraction import extract_pdf_text
from app.services.extraction.pdf_layout import TextBlock, reconstruct_columns, text_quality_warnings


def test_column_layout_is_read_column_first():
    with pymupdf.open() as doc:
        page=doc.new_page()
        for x,y,t in [(40,50,"Left first"),(330,50,"Right first"),
                      (40,100,"Left second"),(330,100,"Right second")]:
            page.insert_text((x,y),t)
        result=extract_pdf_text(doc.tobytes())
    assert result.text.splitlines()==["Left first","Left second","Right first","Right second"]
    assert ("complex_layout",1) in {(w.code,w.page_number) for w in result.warnings}
    assert result.text[result.pages[0].start_offset:result.pages[0].end_offset]==result.pages[0].text


def test_rtl_column_order():
    blocks=[TextBlock(10,30,100,45,"ימין"), TextBlock(10,60,100,75,"שמאל"),
            TextBlock(350,30,430,45,"עברית"), TextBlock(350,60,430,75,"תוכנה")]
    text,warnings=reconstruct_columns(blocks,600)
    assert text=="עברית\nתוכנה\nימין\nשמאל"
    assert warnings==("complex_layout",)


def test_ambiguous_spanning_block_not_reordered():
    blocks=[TextBlock(10,30,100,45,"A"),TextBlock(10,60,100,75,"B"),
            TextBlock(350,30,430,45,"C"),TextBlock(350,60,430,75,"D"),
            TextBlock(20,40,550,55,"Spanning")]
    assert reconstruct_columns(blocks,600)==(None,("complex_layout","ambiguous_reading_order"))


def test_quality_diagnostics():
    assert text_quality_warnings(" ")==("empty_page",)
    assert "replacement_characters" in text_quality_warnings("Text \ufffd")
    assert "suspected_missing_text" in text_quality_warnings("Text \ue000")
    assert text_quality_warnings("?!")==("low_text_density",)
    assert text_quality_warnings("Python")==()


def test_rotated_page_and_geometry_mismatch(monkeypatch):
    from app.services.extraction import pdf_extractor
    with pymupdf.open() as doc:
        page=doc.new_page()
        page.insert_text((40,50),"Original words")
        page.set_rotation(90)
        data=doc.tobytes()
    monkeypatch.setattr(pdf_extractor,"reconstruct_columns",lambda *_:("Different text",("complex_layout",)))
    result=extract_pdf_text(data)
    assert "Original words" in result.text
    assert {w.code for w in result.warnings}>={"ambiguous_reading_order","rotated_text"}

def test_no_gutter_or_vertical_overlap():
    blocks=[TextBlock(100,20,299,30,"A"),TextBlock(100,40,299,50,"B"),
            TextBlock(301,20,400,30,"C"),TextBlock(301,40,400,50,"D")]
    assert reconstruct_columns(blocks,600)==(None,())
