"""Operator-only bounded refresh used by n8n and the local CLI."""
import json
from pathlib import Path
from sqlalchemy import text
from app.core.database import engine, SessionLocal
from app.jobs.discovery import Board, fetch
from app.jobs.repository import refresh

class RefreshBusy(Exception):
    pass

def load_boards(path: Path) -> list[Board]:
    if path.stat().st_size>65536:
        raise ValueError("Board config too large")
    rows=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows,list) or not 1<=len(rows)<=20:
        raise ValueError("Expected 1–20 configured boards")
    boards=[Board.model_validate(row) for row in rows]
    if len({(b.provider,b.slug) for b in boards})!=len(boards):
        raise ValueError("Duplicate board")
    return boards

def run_refresh(path: Path):
    boards=load_boards(path)
    # Session-level global lock coordinates operator jobs across API processes.
    with engine.connect() as lock:
        if not lock.scalar(text("SELECT pg_try_advisory_lock(724985011)")):
            raise RefreshBusy()
        try:
            results=[]
            for board in boards:
                try:
                    postings=fetch(board)
                    with SessionLocal() as session:
                        count=refresh(session,board,postings)
                    results.append({"provider":board.provider,"board":board.slug,"status":"ok","count":count})
                except Exception:
                    results.append({"provider":board.provider,"board":board.slug,"status":"failed","count":None})
            return results
        finally:
            lock.execute(text("SELECT pg_advisory_unlock(724985011)"))
