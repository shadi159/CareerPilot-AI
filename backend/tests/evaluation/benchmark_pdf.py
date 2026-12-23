"""Synthetic extraction benchmark with independently specified reference text."""
from dataclasses import asdict
import json
import pymupdf
from app.core.constants import PDF_PAGE_SEPARATOR
from .ground_truth_schema import DocumentGroundTruth
from .metrics import evaluate_pdf
from .run_dataset import summarize


def _pdf(lines_by_page):
    with pymupdf.open() as document:
        for lines in lines_by_page:
            page=document.new_page()
            for x,y,t in lines:
                page.insert_text((x,y),t)
        return document.tobytes()


def _html(text):
    with pymupdf.open() as document:
        p=document.new_page()
        p.insert_htmlbox(pymupdf.Rect(40,40,555,760),text)
        return document.tobytes()


def _truth(i,pages,phrases=(),status="success",warnings=(),error=None,reading_order=()):
    value={
        "document_id":f"pdf_{i:04d}",
        "expected_text":PDF_PAGE_SEPARATOR.join(pages) if pages else None,
        "pages":[{"page_number":n,"expected_text":text} for n,text in enumerate(pages,1)],
        "required_phrases":[{"text":phrase,"category":"skill","page_number":page} for phrase,page in phrases],
        "reading_order":list(reading_order),
        "expected_outcome":{"status":status,"warnings":list(warnings),"error_code":error},
    }
    return DocumentGroundTruth.model_validate(value)


def benchmark():
    cases=[
        (_pdf([[(40,50,"Example Candidate"),(40,80,"Skills: Python")]]),
         _truth(1,["Example Candidate\nSkills: Python"],[("Python",1)])),
        (_html('<div dir="rtl">מהנדס תוכנה<br>כישורים טכנולוגיים</div>'),
         _truth(2,["מהנדס תוכנה\nכישורים טכנולוגיים"],[("מהנדס תוכנה",1)])),
        (_html('<div dir="rtl">כישורים: Python, React</div><div dir="ltr">Software Engineer</div>'),
         _truth(3,["כישורים: Python, React\nSoftware Engineer"],[("Python",1),("React",1)])),
        (_pdf([[(40,50,"Left first"),(330,50,"Right first"),(40,100,"Left second"),(330,100,"Right second")]]),
         _truth(4,["Left first\nLeft second\nRight first\nRight second"],[("Right second",1)],
                "success_with_warnings",[{"code":"complex_layout","page_number":1}],reading_order=[
                    {"block_id":f"block_{n:04d}","page_number":1,"block_type":"paragraph",
                     "expected_text":part,"start_offset":start,"end_offset":start+len(part)}
                    for n,(part,start) in enumerate([("Left first",0),("Left second",11),("Right first",23),("Right second",35)],1)
                ])),
        (_pdf([[(40,50,"Python")],[],[(40,50,"React")]]),
         _truth(5,["Python","","React"],[("Python",1),("React",3)],"success_with_warnings",
                [{"code":"empty_page","page_number":2}])),
        (b"not a PDF",_truth(6,[],status="failure",error="TEXT_EXTRACTION_FAILED")),
    ]
    return summarize([{"document_id":truth.document_id,"metrics":asdict(evaluate_pdf(content,truth))}
                      for content,truth in cases])


if __name__=="__main__":
    print(json.dumps(benchmark(),indent=2,ensure_ascii=False))
