"""Report aggregate PDF extraction metrics for a selected local dataset split.

Only document IDs and numeric/boolean metrics are emitted; never resume text.
"""
import argparse
from dataclasses import asdict
import json
from pathlib import Path
from statistics import mean
from .dataset_loader import load_dataset
from .metadata_schema import DatasetSplit
from .metrics import evaluate_pdf


def summarize(rows):
    metrics=[row["metrics"] for row in rows]
    aggregate={}
    for key in metrics[0] if metrics else []:
        values=[item[key] for item in metrics if item[key] is not None]
        aggregate[key]=mean(values) if values else None
    return {"case_count":len(rows),"aggregate":aggregate,"cases":rows}


def evaluate_dataset(root:Path,split:DatasetSplit):
    rows=[{"document_id":case.metadata.document_id,
           "metrics":asdict(evaluate_pdf(case.pdf_bytes,case.ground_truth))}
          for case in load_dataset(root,split)]
    return summarize(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--split",type=DatasetSplit,choices=list(DatasetSplit),required=True)
    args=parser.parse_args()
    print(json.dumps(evaluate_dataset(args.root,args.split),indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()
