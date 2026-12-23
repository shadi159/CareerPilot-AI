import json
from pathlib import Path

import pytest

from evaluation.dataset_loader import DatasetManifest, load_dataset
from evaluation.metadata_schema import DatasetSplit


def write_case(root: Path, id="pdf_0001", group="sample1", split="development"):
    item = {"document_id": id, "source_group_id": group, "split": split, "path": f"{split}/{id}"}
    doc = root / item["path"]
    doc.mkdir(parents=True)
    metadata = {**{k: item[k] for k in ("document_id", "source_group_id", "split")},
                "schema_version": "1.0.0", "synthetic": True, "categories":["language"],
                "font_families":["Helvetica"], "font_styles":["Regular"], "producer":"Synthetic fixture",
                "language":"en", "base_direction":"ltr", "layout":"single_column", "page_count":1}
    truth = {"document_id":id, "schema_version":"2.0.0","expected_text":"Python",
             "pages":[{"page_number":1,"expected_text":"Python"}],
             "expected_outcome":{"status":"success"}}
    (doc/"metadata.json").write_text(json.dumps(metadata),encoding="utf8")
    (doc/"ground_truth.json").write_text(json.dumps(truth),encoding="utf8")
    (doc/"document.pdf").write_bytes(b"%PDF-raw fixture")
    return item, doc


def manifest(root, entries):
    (root/"manifest.json").write_text(json.dumps({"dataset_name":"test","dataset_version":"1.0.0",
        "schema_version":"1.0.0","documents":entries}),encoding="utf8")


def test_load_and_isolate_splits(tmp_path):
    a,_=write_case(tmp_path)
    b,bd=write_case(tmp_path,"pdf_0002","sample2","held_out")
    (bd/"document.pdf").unlink()
    manifest(tmp_path,[a,b])
    cases=load_dataset(tmp_path,DatasetSplit.DEVELOPMENT)
    assert len(cases)==1 and cases[0].ground_truth.expected_text=="Python"
    assert cases[0].pdf_bytes.startswith(b"%PDF")
    with pytest.raises(FileNotFoundError):
        load_dataset(tmp_path)


def test_reject_duplicate_and_leaked_groups(tmp_path):
    a,_=write_case(tmp_path)
    manifest(tmp_path,[a,a])
    with pytest.raises(ValueError,match="Duplicate"):
        load_dataset(tmp_path)
    b,_=write_case(tmp_path,"pdf_0002","sample1","held_out")
    manifest(tmp_path,[a,b])
    with pytest.raises(ValueError,match="span dataset splits"):
        load_dataset(tmp_path)


def test_no_traversal(tmp_path):
    a,_=write_case(tmp_path)
    a["path"]="../private"
    manifest(tmp_path,[a])
    with pytest.raises(ValueError,match="Manifest path"):
        load_dataset(tmp_path)


@pytest.mark.parametrize("mutation,pattern", [
    ("missing_version","explicit schema_version"),
    ("wrong_id","annotations disagree"),
    ("wrong_page_count","page counts disagree"),
])
def test_metadata_integrity(tmp_path,mutation,pattern):
    a,d=write_case(tmp_path)
    manifest(tmp_path,[a])
    p=d/"metadata.json"; data=json.loads(p.read_text())
    if mutation=="missing_version": data.pop("schema_version")
    elif mutation=="wrong_id": data["document_id"]="pdf_0003"
    else:data["page_count"]=2
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError,match=pattern):
        load_dataset(tmp_path)


def test_require_explicit_page_boundaries(tmp_path):
    a,d=write_case(tmp_path)
    manifest(tmp_path,[a])
    p=d/"metadata.json"; data=json.loads(p.read_text());data["page_count"]=2;p.write_text(json.dumps(data))
    p=d/"ground_truth.json"; data=json.loads(p.read_text());data["pages"]=[]
    data["required_phrases"]=[{"text":"Python","category":"skill"}];p.write_text(json.dumps(data))
    with pytest.raises(ValueError,match="require page annotations"):
        load_dataset(tmp_path)
