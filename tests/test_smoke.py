"""Offline smoke set: a recorded run and the fetch cache it read must stay reproducible.

tests/smoke holds a finished run exactly as the MCP tools wrote it, the cached response
bodies it fetched, and the scores `resnyn eval` gave it. Current code has to rebuild the
same ledger, report and scores from those files with no network and no agent, so a change
to the extractor, passage splitter, quote matcher, report builder or metrics that alters
old runs fails here. When the change is intended, re-record: python3 -m tests.smoke.record
"""

import json
import shutil
import sys
from pathlib import Path

import pytest

from resnyn import cli, config
from resnyn.runs import metrics, report, store
from resnyn.runs.replay import replay

SMOKE = Path(__file__).parent / "smoke"
EXPECTED = json.loads((SMOKE / "expected.json").read_text("utf-8"))


@pytest.fixture
def recorded(tmp_path, monkeypatch):
    """Copies of the recorded runs and cache in the test's own directories, offline."""
    store._open_runs.clear()
    shutil.copytree(SMOKE / "runs", config.RUNS_DIR)
    shutil.copytree(SMOKE / "cache", config.CACHE_DIR)
    monkeypatch.setattr(config, "OFFLINE", True)
    return [store.Run.open(run_id) for run_id in sorted(EXPECTED)]


def test_every_recorded_run_has_expected_scores():
    assert sorted(p.name for p in (SMOKE / "runs").iterdir()) == sorted(EXPECTED)


@pytest.mark.parametrize("trafilatura_installed", [False, True])
def test_recorded_runs_replay_to_the_same_ledger(recorded, monkeypatch, trafilatura_installed):
    """With or without the extract extra: replay uses the extractor the run recorded."""
    if trafilatura_installed:
        pytest.importorskip("trafilatura")
    else:
        monkeypatch.setitem(sys.modules, "trafilatura", None)
    for run in recorded:
        result = replay(run)
        assert result["problems"] == [] and result["differences"] == [], run.id
        assert result["calls"] == result["recorded"] > 0


def test_recorded_runs_rebuild_the_same_report_and_scores(recorded):
    tasks = metrics.load_tasks(SMOKE / "tasks.jsonl")
    for run in recorded:
        markdown, data = report.rerender(run)
        assert markdown == (run.path / "report.md").read_text("utf-8")
        assert data == json.loads((run.path / "report.json").read_text("utf-8"))
        assert metrics.score(run, metrics.task_for(run, tasks)) == EXPECTED[run.id]


def test_replay_names_an_extractor_this_install_lacks(recorded, monkeypatch, capsys):
    """A run recorded with trafilatura can't be re-extracted without it; say so plainly."""
    monkeypatch.setitem(sys.modules, "trafilatura", None)
    run = recorded[0]
    next(d for d in run.ledger["documents"] if d.get("extractor") == "stdlib")[
        "extractor"] = "trafilatura"
    assert cli.main(["replay", run.id]) == 1
    out = capsys.readouterr().out
    assert "the run extracted this page with trafilatura, this install used stdlib" in out
