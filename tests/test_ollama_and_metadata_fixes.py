"""Unit and API tests for metadata detection, Ollama pipeline, and progress/status endpoints."""

import json
import threading

from fastapi.testclient import TestClient
import pytest

from app import config
from app.main import app
from app.models.schemas import (
    AnalysisMode,
    AnalysisReport,
    AnalysisRequest,
    DocumentExtractionData,
    LanguageCode,
    MetadataReviewDecision,
    MetadataReviewRequest,
    PageTextItem,
)
from app.services import metadata_service
from app.services.analysis_service import analysis_service
from app.services.analysis_validator import validate_report_against_document
from app.services.ollama_service import (
    OllamaService,
    OllamaServiceError,
    _recover_exact_quote,
)


def _make_doc(pages_text: list[str], document_id: str = "e" * 32) -> DocumentExtractionData:
    pages = [
        PageTextItem(physical_page=i, text=t, char_count=len(t))
        for i, t in enumerate(pages_text, start=1)
    ]
    return DocumentExtractionData(
        document_id=document_id,
        original_filename="test-paper.pdf",
        total_pages=len(pages),
        total_characters=sum(p.char_count for p in pages),
        pages=pages,
        created_at="2026-12-10T00:00:00+00:00",
    )


def test_metadata_detects_multiline_title_and_standalone_author_before_affiliation():
    page1 = (
        "The Journal of African History (2025), 66, e3, 1–18\n"
        "doi:10.1017/S0021853725000131\n"
        "RESEARCH ARTICLE\n"
        "Africans Championed Free Trade: Violence, Sovereignty,\n"
        "and Competition in the Era of Atlantic Slave Trade\n"
        "Ana Lucia Araujo\n"
        "Howard University, Washington, DC, USA\n"
        "Email: aaraujo@howard.edu\n"
        "Abstract\n"
        "This article examines the central role of West Central Africa in the development "
        "of free trade and free markets from the rise of the Atlantic slave trade through at least until the end.\n"
        "© The Author(s), 2025. Published by Cambridge University Press."
    )
    doc = _make_doc([page1])
    review = metadata_service.detect_metadata(doc)
    metadata_service.validate_metadata_evidence(review, doc)

    assert review.title.value == (
        "Africans Championed Free Trade: Violence, Sovereignty, "
        "and Competition in the Era of Atlantic Slave Trade"
    )
    assert review.authors.value == ["Ana Lucia Araujo"]
    assert review.publication_year.value == "2025"
    assert review.detected_language.value == LanguageCode.EN


def test_recover_exact_quote_handles_pdf_hyphenation_and_rejects_fabricated_text():
    chunk_text = (
        "This article examines the central role of West Central Africa in the development "
        "of a global capitalist econ-\n  omy during the eighteenth century."
    )
    recovered = _recover_exact_quote(
        "central role of West Central Africa in the development of a global capitalist economy during the eighteenth century.",
        chunk_text,
    )
    assert recovered is not None
    assert " ".join(recovered.split()) in " ".join(chunk_text.split())
    assert _recover_exact_quote("completely fabricated quote not in text", chunk_text) is None


def test_general_translation_glossary_is_applied_to_outline_and_mind_map_fields():
    service = OllamaService()
    report = {
        "outline": [{"title_tw": "Atlantic trade 的發展"}],
        "mind_map": {"root": {"label_tw": "Atlantic trade", "children": []}},
    }
    glossary = [{"term_original": "Atlantic trade", "term_tw": "大西洋貿易"}]

    polished = service._polish_general_translations(report, glossary)

    assert polished["outline"][0]["title_tw"] == "大西洋貿易的發展"
    assert polished["mind_map"]["root"]["label_tw"] == "大西洋貿易"


def test_general_translation_retries_mixed_english_and_preserves_glossary(monkeypatch):
    service = OllamaService()
    prompts = []
    glossary = [{"term_original": "Atlantic trade", "term_tw": "大西洋貿易"}]

    def fake_chat(system, user, **_kwargs):
        prompts.append((system, user))
        return json.dumps({"text": "大西洋貿易大致忽視此項變化。"}, ensure_ascii=False)

    monkeypatch.setattr(service, "_chat", fake_chat)
    report = {
        "research_findings": {
            "summary_tw": "Atlantic trade largely 忽視此項變化。",
            "summary_original": "The source describes the change.",
            "evidence": [{
                "page_number": 3,
                "original_quote": "The source describes the change.",
            }],
        }
    }

    polished = service._polish_general_translations(report, glossary)

    assert polished["research_findings"]["summary_tw"] == "大西洋貿易大致忽視此項變化。"
    assert len(prompts) == 1
    assert "preserving its claims and scope" in prompts[0][0]
    assert "Atlantic trade" in prompts[0][1]
    assert "The source describes the change." in prompts[0][1]


def test_general_translation_keeps_residual_english_after_single_repair(monkeypatch, caplog):
    service = OllamaService()
    monkeypatch.setattr(
        service,
        "_chat",
        lambda *_args, **_kwargs: json.dumps({"text": "研究仍 largely 忽視該結果。"}),
    )

    report = {"conclusion": {"summary_tw": "研究 largely 忽視該結果。"}}
    polished = service._polish_general_translations(report, [])

    assert polished["conclusion"]["summary_tw"] == "研究仍 largely 忽視該結果。"
    assert "keeping text" in caplog.text


def test_general_translation_filters_only_severely_mixed_optional_key_point(monkeypatch):
    service = OllamaService()
    monkeypatch.setattr(
        service,
        "_chat",
        lambda *_args, **_kwargs: json.dumps({"text": "alpha beta gamma delta epsilon"}),
    )
    report = {
        "key_points": [
            {"topic_tw": "alpha beta gamma delta epsilon", "statement": {"summary_tw": "摘要"}},
            *[
                {"topic_tw": f"第 {index} 項有效重點", "statement": {"summary_tw": "繁體摘要"}}
                for index in range(2, 7)
            ],
        ]
    }

    polished = service._polish_general_translations(report, [])

    assert len(polished["key_points"]) == 5
    assert all("alpha beta gamma delta epsilon" not in item["topic_tw"] for item in polished["key_points"])


def test_general_translation_preserves_severely_mixed_required_summary_when_no_fallback(monkeypatch, caplog):
    service = OllamaService()
    monkeypatch.setattr(
        service,
        "_chat",
        lambda *_args, **_kwargs: json.dumps({"text": "alpha beta gamma delta epsilon"}),
    )
    report = {"conclusion": {"summary_tw": "alpha beta gamma delta epsilon"}}

    polished = service._polish_general_translations(report, [])

    assert polished["conclusion"]["summary_tw"] == "alpha beta gamma delta epsilon"
    assert "keeping text" in caplog.text


def test_general_translation_repair_error_keeps_existing_text(monkeypatch, caplog):
    service = OllamaService()

    def fail_chat(*_args, **_kwargs):
        raise OllamaServiceError("mock translation repair failure")

    monkeypatch.setattr(service, "_chat", fail_chat)
    report = {"conclusion": {"summary_tw": "研究 largely 忽視此結果。"}}

    polished = service._polish_general_translations(report, [])

    assert polished["conclusion"]["summary_tw"] == "研究 largely 忽視此結果。"
    assert "keeping existing text" in caplog.text


@pytest.mark.parametrize("lang_mode", ["en", "zh-TW", "zh-CN"])
def test_ollama_service_produces_schema_and_evidence_valid_report(tmp_path, monkeypatch, lang_mode):
    uploads = tmp_path / "uploads"
    results = tmp_path / "results"
    uploads.mkdir()
    results.mkdir()
    monkeypatch.setattr(config, "TEMP_RESULTS_DIR", results)

    doc_id = "f" * 32
    if lang_mode == "en":
        pages = [
            (
                "Title: Sample Atlantic Study\n"
                "Authors: Jane Scholar\n"
                "Publication year: 2025\n"
                "Abstract\n"
                "Prior studies overlooked West Central African ports in early trade history. "
                "This article examines how local rulers shaped free trade policies. "
                "I rely on British, French, and Portuguese archival correspondence and maps.\n"
                "Introduction\n"
                "Local authorities kept ports open to competing European traders."
            ),
            (
                "Findings and Discussion\n"
                "The evidence reveals that Ngoyo and Loango resisted European fortress construction. "
                "I argue that African brokers actively enforced open-market rules. "
                "In conclusion, European crowns failed to impose monopolies where local sovereignty held."
            ),
        ]
        detected_lang = LanguageCode.EN
    elif lang_mode == "zh-TW":
        pages = [
            (
                "標題：近代海商貿易與港口自主權研究\n"
                "作者：林學者\n"
                "出版年份：2025\n"
                "摘要\n"
                "既有研究多忽視地方港埠在跨國貿易體系中的能動性。"
                "本研究旨在探討十八世紀港埠統治者如何維持自由通商秩序。"
                "本文採用檔案文書、航海日誌與歷史地圖作為主要史料進行比較分析。"
            ),
            (
                "研究發現與結論\n"
                "研究發現當地政權透過向各國商船開放港口來防止單一勢力壟斷。"
                "作者主張地方政治主體性決定了海上貿易規範的形成。"
                "總結而言，外部強權並未成功建立長期商業壟斷。"
            ),
        ]
        detected_lang = LanguageCode.ZH_TW
    else:
        pages = [
            (
                "标题：近代海商贸易与港口自主权研究\n"
                "作者：林学者\n"
                "出版年份：2025\n"
                "摘要\n"
                "既有研究多忽视地方港埠在跨国贸易体系中的能动性。"
                "本研究旨在探讨十八世纪港埠统治者如何维持自由通商秩序。"
                "本文采用档案文书、航海日志与历史地图作为主要史料进行比较分析。"
            ),
            (
                "研究发现与结论\n"
                "研究发现当地政权通过向各国商船开放港口来防止单一势力垄断。"
                "作者主张地方政治主体性决定了海上贸易规范的形成。"
                "总结而言，外部强权并未成功建立长期商业垄断。"
            ),
        ]
        detected_lang = LanguageCode.ZH_CN

    doc = _make_doc(pages, document_id=doc_id)
    review = metadata_service.detect_metadata(doc)
    review = metadata_service.apply_review(
        review,
        MetadataReviewRequest(
            decision=MetadataReviewDecision.CONFIRMED,
            title=review.title.value,
            authors=review.authors.value,
            publication_year=review.publication_year.value,
            detected_language=detected_lang,
        ),
    )
    metadata_service.save_review(review)

    service = OllamaService(model="qwen3.5:4b", chunk_size=3600)

    def fake_chat(system: str, user: str, num_predict: int = 1400, num_ctx: int = 8192) -> str:
        if "SEGMENT:" in user:
            if "physical page 1" in user:
                if lang_mode == "en":
                    return json.dumps({
                        "items": [
                            {
                                "kind": "background",
                                "summary": "Prior studies overlooked West Central African ports.",
                                "summary_tw": "既有研究忽視了西中非港口在早期貿易史的角色。",
                                "quote": "Prior studies overlooked West Central African ports in early trade history.",
                            },
                            {
                                "kind": "objective",
                                "summary": "The article examines how local rulers shaped free trade.",
                                "summary_tw": "本文旨在探討當地統治者如何塑造自由貿易政策。",
                                "quote": "This article examines how local rulers shaped free trade policies.",
                            },
                            {
                                "kind": "method",
                                "summary": "The author relies on British, French, and Portuguese archival correspondence and maps.",
                                "summary_tw": "作者採用英、法、葡檔案書信與地圖作為研究史料。",
                                "quote": "I rely on British, French, and Portuguese archival correspondence and maps.",
                            },
                        ]
                    })
                if lang_mode == "zh-TW":
                    return json.dumps({
                        "items": [
                            {
                                "kind": "background",
                                "summary": "既有研究多忽視地方港埠在跨國貿易體系中的能動性。",
                                "summary_tw": "既有研究多忽視地方港埠在跨國貿易體系中的能動性。",
                                "quote": "既有研究多忽視地方港埠在跨國貿易體系中的能動性。",
                            },
                            {
                                "kind": "objective",
                                "summary": "本研究旨在探討十八世紀港埠統治者如何維持自由通商秩序。",
                                "summary_tw": "本研究旨在探討十八世紀港埠統治者如何維持自由通商秩序。",
                                "quote": "本研究旨在探討十八世紀港埠統治者如何維持自由通商秩序。",
                            },
                            {
                                "kind": "method",
                                "summary": "本文採用檔案文書、航海日誌與歷史地圖作為主要史料。",
                                "summary_tw": "本文採用檔案文書、航海日誌與歷史地圖作為主要史料。",
                                "quote": "本文採用檔案文書、航海日誌與歷史地圖作為主要史料進行比較分析。",
                            },
                        ]
                    })
                return json.dumps({
                    "items": [
                        {
                            "kind": "background",
                            "summary": "既有研究多忽视地方港埠的能动性。",
                            "summary_tw": "既有研究多忽視地方港埠在跨國貿易體系中的能動性。",
                            "quote": "既有研究多忽视地方港埠在跨国贸易体系中的能动性。",
                        },
                        {
                            "kind": "objective",
                            "summary": "本研究旨在探讨港埠统治者如何维持自由通商秩序。",
                            "summary_tw": "本研究旨在探討十八世紀港埠統治者如何維持自由通商秩序。",
                            "quote": "本研究旨在探讨十八世纪港埠统治者如何维持自由通商秩序。",
                        },
                        {
                            "kind": "method",
                            "summary": "本文采用档案文书、航海日志与历史地图。",
                            "summary_tw": "本文採用檔案文書、航海日誌與歷史地圖作為主要史料。",
                            "quote": "本文采用档案文书、航海日志与历史地图作为主要史料进行比较分析。",
                        },
                    ]
                })

            # Page 2
            if lang_mode == "en":
                return json.dumps({
                    "items": [
                        {
                            "kind": "finding",
                            "summary": "Ngoyo and Loango resisted European fortress construction.",
                            "summary_tw": "研究發現恩戈約與洛安哥抵抗歐洲人興建堡壘。",
                            "quote": "The evidence reveals that Ngoyo and Loango resisted European fortress construction.",
                        },
                        {
                            "kind": "argument",
                            "summary": "The author argues that African brokers enforced open-market rules.",
                            "summary_tw": "作者主張非洲仲介商主動維繫開放市場規範。",
                            "quote": "I argue that African brokers actively enforced open-market rules.",
                        },
                        {
                            "kind": "conclusion",
                            "summary": "European crowns failed to impose monopolies where local sovereignty held.",
                            "summary_tw": "作者結論指出，在地方主權穩固處歐洲王室未能強加壟斷。",
                            "quote": "In conclusion, European crowns failed to impose monopolies where local sovereignty held.",
                        },
                    ]
                })
            if lang_mode == "zh-TW":
                return json.dumps({
                    "items": [
                        {
                            "kind": "finding",
                            "summary": "研究發現當地政權向各國商船開放港口以防壟斷。",
                            "summary_tw": "研究發現當地政權透過向各國商船開放港口來防止單一勢力壟斷。",
                            "quote": "研究發現當地政權透過向各國商船開放港口來防止單一勢力壟斷。",
                        },
                        {
                            "kind": "argument",
                            "summary": "作者主張地方政治主體性決定了海上貿易規範的形成。",
                            "summary_tw": "作者主張地方政治主體性決定了海上貿易規範的形成。",
                            "quote": "作者主張地方政治主體性決定了海上貿易規範的形成。",
                        },
                        {
                            "kind": "conclusion",
                            "summary": "總結而言，外部強權並未成功建立長期商業壟斷。",
                            "summary_tw": "總結而言，外部強權並未成功建立長期商業壟斷。",
                            "quote": "總結而言，外部強權並未成功建立長期商業壟斷。",
                        },
                    ]
                })
            return json.dumps({
                "items": [
                    {
                        "kind": "finding",
                        "summary": "研究发现当地政权开放港口以防止垄断。",
                        "summary_tw": "研究發現當地政權透過向各國商船開放港口來防止單一勢力壟斷。",
                        "quote": "研究发现当地政权通过向各国商船开放港口来防止单一势力垄断。",
                    },
                    {
                        "kind": "argument",
                        "summary": "作者主张地方政治主体性决定了贸易规范。",
                        "summary_tw": "作者主張地方政治主體性決定了海上貿易規範的形成。",
                        "quote": "作者主张地方政治主体性决定了海上贸易规范的形成。",
                    },
                    {
                        "kind": "conclusion",
                        "summary": "总结而言，外部强权并未成功建立长期商业垄断。",
                        "summary_tw": "總結而言，外部強權並未成功建立長期商業壟斷。",
                        "quote": "总结而言，外部强权并未成功建立长期商业垄断。",
                    },
                ]
            })

        if "CANDIDATES:" in user:
            return json.dumps({"sections": [{"index": 0, "title_tw": "摘要"}, {"index": 1, "title_tw": "導論"}]})

        if "Synthesize the 6 academic analysis sections" in user:
            return json.dumps({
                "paper_title_tw": "大西洋自由貿易研究範例",
                "sections": {
                    "research_background": {
                        "evidence_indices": [0],
                        "summary": "Prior studies overlooked West Central African ports." if lang_mode == "en" else "既有研究忽略地方港埠能動性。",
                        "summary_tw": "既有研究忽視了地方港口在跨國貿易史中的能動性。",
                        "subtopics": [{"label_tw": "研究脈絡", "label_original": "Research context", "evidence_index": 0}],
                    },
                    "research_objectives": {
                        "evidence_indices": [1],
                        "summary": "This article examines how local rulers shaped free trade." if lang_mode == "en" else "本研究探討港埠統治者維持自由通商秩序。",
                        "summary_tw": "本文旨在探討地方統治者如何維繫並塑造自由貿易秩序。",
                        "subtopics": [{"label_tw": "研究問題", "label_original": "Research goal", "evidence_index": 1}],
                    },
                    "methodology": {
                        "evidence_indices": [2],
                        "summary": "The author relies on archival correspondence and maps." if lang_mode == "en" else "本文採用檔案文書與地圖史料。",
                        "summary_tw": "本文運用檔案書信、日誌與歷史地圖進行文獻分析。",
                        "subtopics": [{"label_tw": "檔案史料", "label_original": "Archival sources", "evidence_index": 2}],
                    },
                    "research_findings": {
                        "evidence_indices": [3],
                        "summary": "Local states resisted European fortress construction." if lang_mode == "en" else "研究發現當地開放港口以防壟斷。",
                        "summary_tw": "研究發現當地政權透過開放港口與抵制堡壘來防止壟斷。",
                        "subtopics": [{"label_tw": "開放港口", "label_original": "Open ports", "evidence_index": 3}],
                    },
                    "core_arguments": {
                        "evidence_indices": [4],
                        "summary": "African brokers actively enforced open-market rules." if lang_mode == "en" else "作者主張地方主體性決定貿易規範。",
                        "summary_tw": "作者主張地方主體性主動塑造了開放市場與貿易規範。",
                        "subtopics": [{"label_tw": "主體性論點", "label_original": "Agency thesis", "evidence_index": 4}],
                    },
                    "conclusion": {
                        "evidence_indices": [5],
                        "summary": "European crowns failed to impose monopolies." if lang_mode == "en" else "外部強權未成功建立長期商業壟斷。",
                        "summary_tw": "結論指出外部強權未能在地方主權穩固處建立長期壟斷。",
                        "subtopics": [{"label_tw": "主權結論", "label_original": "Sovereignty outcome", "evidence_index": 5}],
                    },
                },
            })

        return json.dumps({
            "level": "highly_relevant",
            "reasons": [1],
            "related_sections": [0],
            "recommended_reading": [3],
        })

    monkeypatch.setattr(service, "_chat", fake_chat)

    req = AnalysisRequest(document_id=doc_id, analysis_mode=AnalysisMode.GENERAL)
    candidate = service.analyze_literature(req, doc)
    from app.main import _paper_metadata_from_review
    candidate["metadata"] = _paper_metadata_from_review(review)

    report = AnalysisReport.model_validate(candidate)
    validate_report_against_document(report, doc)
    assert len(report.mind_map.root.children) == 6
    assert all(len(child.children) >= 1 for child in report.mind_map.root.children)


def test_ollama_service_error_returns_structured_message_and_progress_idle(tmp_path, monkeypatch):
    uploads = tmp_path / "uploads"
    results = tmp_path / "results"
    uploads.mkdir()
    results.mkdir()
    monkeypatch.setattr(config, "TEMP_UPLOADS_DIR", uploads)
    monkeypatch.setattr(config, "TEMP_RESULTS_DIR", results)
    monkeypatch.setattr(analysis_service, "_work_lock", threading.Lock())

    doc_id = "1" * 32
    doc = _make_doc(["Sample academic text for error handling test."], document_id=doc_id)
    (uploads / f"{doc_id}.pdf").write_bytes(b"%PDF-1.4")
    (results / f"{doc_id}.json").write_text(doc.model_dump_json(), encoding="utf-8")
    review = metadata_service.apply_review(
        metadata_service.unrecognized_review(doc_id),
        MetadataReviewRequest(decision=MetadataReviewDecision.SKIPPED),
    )
    metadata_service.save_review(review)

    def fail_ollama(_req, _doc):
        raise OllamaServiceError("無法連接本機 Ollama（請確認 Ollama 已啟動）。")

    monkeypatch.setattr(analysis_service, "executor", fail_ollama)

    client = TestClient(app)
    resp = client.post("/api/analysis", json={"document_id": doc_id, "analysis_mode": "general"})
    assert resp.status_code == 500
    body = resp.json()
    assert body["error_code"] == "ANALYSIS_EXECUTION_FAILED"
    assert "無法連接本機 Ollama" in body["message"]

    prog = client.get(f"/api/analysis/{doc_id}/progress")
    assert prog.status_code == 200
    assert prog.json()["active"] is False

    status_res = client.get("/api/ollama/status")
    assert status_res.status_code == 200
    assert "model" in status_res.json()
