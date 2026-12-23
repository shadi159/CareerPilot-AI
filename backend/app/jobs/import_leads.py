"""Import an operator-verified JSON delta. Run from backend; no network requests."""
import argparse
from pathlib import Path
from app.core.database import SessionLocal
from .lead_sources import load_leads, import_leads


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('--validate-only',action='store_true')
    args=parser.parse_args()
    try:
        leads=load_leads(args.file)
    except (OSError,ValueError):
        parser.error('Invalid lead file. See LEAD_SOURCES.md for required fields.')
    if args.validate_only:
        print(f'{len(leads)} valid records; no database changes')
        return 0
    with SessionLocal() as db:
        count=import_leads(db,leads)
    print(f'{count} verified records imported or updated; ATS duplicates left unchanged')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
