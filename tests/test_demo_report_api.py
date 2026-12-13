"""Offline demo-report route tests; no AI executor or network is used."""

import pytest
from fastapi import HTTPException

from app import config
from app.main import get_demo_report
from app.models.schemas import AnalysisReport
from app.services.analysis_service import analysis_service
from tests.test_analysis_acceptance import make_candidate


def test_demo_report_returns_404_when_static_report_is_not_installed(
    tmp_path, monkeypatch
):
    report_path = tmp_path / "demo_report.json"
    monkeypatch.setattr(config, "DEMO_REPORT_PATH", report_path)

    with pytest.raises(HTTPException) as raised:
        get_demo_report()

    assert raised.value.status_code == 404


def test_demo_report_rejects_invalid_static_json(tmp_path, monkeypatch):
    report_path = tmp_path / "demo_report.json"
    report_path.write_text("{invalid", encoding="utf-8")
    monkeypatch.setattr(config, "DEMO_REPORT_PATH", report_path)

    with pytest.raises(HTTPException) as raised:
        get_demo_report()

    assert raised.value.status_code == 500


def test_demo_report_loads_schema_valid_static_data_without_running_executor(
    tmp_path, monkeypatch
):
    report_path = tmp_path / "demo_report.json"
    candidate = make_candidate()
    report_path.write_text(
        AnalysisReport.model_validate(candidate).model_dump_json(indent=2),
        encoding="utf-8",
    )
    monkeypatch.setattr(config, "DEMO_REPORT_PATH", report_path)

    def forbidden_executor(*_args, **_kwargs):
        pytest.fail("Demo loading must not invoke the analysis executor")

    monkeypatch.setattr(analysis_service, "executor", forbidden_executor)
    report = get_demo_report()

    assert isinstance(report, AnalysisReport)
    assert report.document_id == candidate["document_id"]
    assert report.mind_map.root.children
