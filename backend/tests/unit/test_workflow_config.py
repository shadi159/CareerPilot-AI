import json
from pathlib import Path
import pytest
from app.automation.job_refresh import load_boards

def test_workflow_uses_credential_not_secret():
    root=Path(__file__).resolve().parents[3]
    workflow=json.loads((root/"automation/job-refresh.n8n.json").read_text())
    assert workflow["active"] is False
    assert workflow["nodes"][1]["parameters"]["genericAuthType"]=="httpHeaderAuth"
    assert workflow["settings"]["timezone"]=="Asia/Jerusalem"
    assert "credentials" not in workflow["nodes"][1]

def test_board_validation(tmp_path):
    path=tmp_path/"boards.json"
    path.write_text('[{"provider":"ashby","slug":"demo","company":"Demo"}]')
    assert load_boards(path)[0].slug=="demo"
    path.write_text("[]")
    with pytest.raises(ValueError):load_boards(path)
