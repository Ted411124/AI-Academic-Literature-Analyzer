"""Focused tests for general-mode evidence reduction and terminology prompts."""

import json
from types import SimpleNamespace

from app.models.schemas import (
    AnalysisMode,
    AnalysisReport,
    AnalysisRequest,
    ChunkSourceSpan,
    DocumentExtractionData,
    LanguageCode,
    PageTextItem,
    TextChunk,
)
from app.services.analysis_validator import validate_report_against_document
from app.services.ollama_service import OllamaService
from tests.test_analysis_acceptance import make_candidate


def _evidence(index: int) -> dict:
    return {
        "kind": "finding",
        "page_number": index + 1,
        "summary": f"Source summary {index}.",
        "summary_tw": f"來源整理 {index}。",
        "quote": f"The verified source statement {index} is present.",
    }


def test_general_evidence_reduction_returns_only_original_verified_records():
    service = OllamaService()
    calls = []

    def fake_chat(_system, user, **_kwargs):
        calls.append(user)
        return json.dumps({"selected_indices": [0, 2, 4]})

    service._chat = fake_chat
    records = [_evidence(index) for index in range(18)]
    reduced = service._reduce_general_evidence({"research_findings": records})

    assert len(calls) == 3
    assert all("EVIDENCE REDUCTION" in prompt for prompt in calls)
    assert 0 < len(reduced["research_findings"]) < len(records)
    assert all(item in records for item in reduced["research_findings"])
    assert all(item["quote"].startswith("The verified source statement") for item in reduced["research_findings"])


def test_general_glossary_accepts_only_terms_anchored_in_verified_quote():
    service = OllamaService()

    def fake_chat(_system, _user, **_kwargs):
        return json.dumps({
            "terms": [
                {"term_original": "verified source", "term_tw": "已核對來源", "evidence_index": 0},
                {"term_original": "outside term", "term_tw": "外部術語", "evidence_index": 0},
                {"term_original": "verified source", "term_tw": "重複詞條", "evidence_index": 0},
            ]
        })

    service._chat = fake_chat
    glossary = service._build_dynamic_glossary({"finding": [_evidence(0)]})

    assert glossary == [{"term_original": "verified source", "term_tw": "已核對來源"}]


def test_glossary_can_be_sampled_from_document_chunks_and_reused_in_general_prompt():
    service = OllamaService()
    glossary_prompt = []

    def fake_chat(_system, user, **_kwargs):
        if "SOURCE QUOTES:" in user:
            glossary_prompt.append(user)
            return json.dumps({
                "terms": [{
                    "term_original": "local governance",
                    "term_tw": "地方治理",
                    "evidence_index": 0,
                }]
            })
        return json.dumps({"items": []})

    service._chat = fake_chat
    source_text = "The study describes local governance across several cases."
    chunk = TextChunk(
        chunk_id="doc:p0001:c0000",
        chunk_index=0,
        text=source_text,
        source_spans=[ChunkSourceSpan(
            physical_page=1,
            start_offset=0,
            end_offset=len(source_text),
        )],
    )
    glossary = service._build_dynamic_glossary([chunk])
    service._extract_chunk(
        chunk,
        1,
        1,
        LanguageCode.EN,
        general_mode=True,
        glossary=glossary,
    )

    assert glossary == [{"term_original": "local governance", "term_tw": "地方治理"}]
    assert "local governance" in glossary_prompt[0]


def test_actor_relation_and_explicit_limitation_constraints_are_general_only():
    chunk = TextChunk(
        chunk_id="doc:p0001:c0000",
        chunk_index=0,
        text="The source says that one group supported another group.",
        source_spans=[ChunkSourceSpan(
            physical_page=1,
            start_offset=0,
            end_offset=len("The source says that one group supported another group."),
        )],
    )
    service = OllamaService()
    prompts = []

    def fake_chat(system, _user, **_kwargs):
        prompts.append(system)
        return json.dumps({"items": []})

    service._chat = fake_chat
    service._extract_chunk(chunk, 1, 1, LanguageCode.EN, general_mode=True)
    service._extract_chunk(chunk, 1, 1, LanguageCode.EN, general_mode=False)

    assert "grammatical subject/actor" in prompts[0]
    assert "explicitly acknowledges" in prompts[0]
    assert "grammatical subject/actor" not in prompts[1]
    assert "explicitly acknowledges" not in prompts[1]


def test_general_mode_recovers_conclusion_from_thematic_final_chapter_and_validates_quote(
    monkeypatch,
):
    closing_quote = (
        "Taken together, the evidence shows that the pattern persisted across the cases examined.[12]"
    )
    candidate = make_candidate()
    source_quotes = []

    def collect_quotes(value):
        if isinstance(value, dict):
            quote = value.get("original_quote")
            if isinstance(quote, str):
                source_quotes.append(quote)
            for child in value.values():
                collect_quotes(child)
        elif isinstance(value, list):
            for child in value:
                collect_quotes(child)

    collect_quotes(candidate)
    first_page = "\n".join([
        "Title: Sample Study.",
        "Authors: A. Writer.",
        "Year: 2024.",
        "English.",
        *source_quotes,
        "Introduction.",
        "Earlier literature discusses the issue in context.",
        "This article examines the specified research question.",
        "The author analyzes documentary records.",
        "The results show the observed pattern.",
        "The author argues that the pattern shaped the cases.",
    ])
    pages_text = [first_page]
    pages_text.extend(
        f"Section {page}\nThe body reports observations for physical page {page}."
        for page in range(2, 9)
    )
    pages_text.extend([
        "Implications for the Study\nThe final discussion connects the preceding findings.",
        f"Implications for the Study\n{closing_quote}",
        "References\nAuthor, A. (2020). A cited work. Journal, 1(1), 1–10.",
    ])
    doc_id = candidate["document_id"]
    document = DocumentExtractionData(
        document_id=doc_id,
        original_filename="synthetic-long-paper.pdf",
        total_pages=len(pages_text),
        total_characters=sum(map(len, pages_text)),
        pages=[
            PageTextItem(physical_page=index, text=text, char_count=len(text))
            for index, text in enumerate(pages_text, start=1)
        ],
        created_at="2026-12-11T00:00:00Z",
    )
    service = OllamaService(chunk_size=5000)
    terminal_prompts = []

    def fake_chat(_system, user, **_kwargs):
        if "constrained Traditional Chinese translation editor" in _system:
            return json.dumps({"text": "示範研究"}, ensure_ascii=False)
        if "TERMINAL CONCLUSION RECOVERY" in user:
            terminal_prompts.append(user)
            return json.dumps({
                "items": [{
                    "kind": "conclusion",
                    "summary": "The findings persisted across the examined cases.",
                    "summary_tw": "研究發現顯示，此一模式持續出現在所檢視的案例中。",
                    "quote": closing_quote,
                }]
            })
        if "SEGMENT:" in user and "physical page 1)" in user:
            return json.dumps({
                "items": [
                    {"kind": "background", "summary": "Prior literature discusses the issue.", "summary_tw": "既有文獻討論此議題。", "quote": "Earlier literature discusses the issue in context."},
                    {"kind": "objective", "summary": "The article examines a research question.", "summary_tw": "本文檢視一項研究問題。", "quote": "This article examines the specified research question."},
                    {"kind": "method", "summary": "The author analyzes documentary records.", "summary_tw": "作者分析文獻紀錄。", "quote": "The author analyzes documentary records."},
                    {"kind": "finding", "summary": "The results show the observed pattern.", "summary_tw": "結果呈現該項觀察模式。", "quote": "The results show the observed pattern."},
                    {"kind": "argument", "summary": "The author argues that the pattern shaped the cases.", "summary_tw": "作者主張此模式形塑了相關案例。", "quote": "The author argues that the pattern shaped the cases."},
                ]
            })
        return json.dumps({"items": []})

    monkeypatch.setattr(service, "_chat", fake_chat)
    monkeypatch.setattr(service, "_build_dynamic_glossary", lambda _chunks: [])
    monkeypatch.setattr(service, "_reduce_general_evidence", lambda grouped: grouped)
    monkeypatch.setattr(service, "_build_outline", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(
        "app.services.ollama_service._infer_primary_language",
        lambda _document: (LanguageCode.EN, "Sample Study"),
    )

    request = AnalysisRequest(document_id=doc_id, analysis_mode=AnalysisMode.GENERAL)
    report_candidate = service.analyze_literature(request, document)
    report_candidate["metadata"] = candidate["metadata"]
    report_candidate["conclusion"]["summary_original"] = (
        "The findings persisted across the examined cases."
    )
    report_candidate["conclusion"]["summary_tw"] = (
        "研究發現顯示，此一模式持續出現在所檢視的案例中。"
    )
    report_candidate["conclusion"]["evidence"] = [{
        "page_number": 10,
        "original_quote": closing_quote,
    }]

    report = AnalysisReport.model_validate(report_candidate)
    validate_report_against_document(report, document)

    assert len(terminal_prompts) == 1
    assert "Implications for the Study" in terminal_prompts[0]
    assert "physical page 10" in terminal_prompts[0]
    assert "one or two complete source sentences" in terminal_prompts[0]
    assert 'kind MUST be exactly conclusion' in terminal_prompts[0]
    assert "footnote markers, punctuation" in terminal_prompts[0]
    assert "preserve it exactly" in terminal_prompts[0]
    assert "A cited work" not in terminal_prompts[0]
    assert "Conclusion\n" not in pages_text[9]
    assert report.conclusion.evidence[0].page_number == 10
    assert report.conclusion.evidence[0].original_quote == closing_quote


def test_terminal_conclusion_pass_rejects_wrong_kind_and_keeps_verbatim_quote_rules():
    quote = "The final evidence supports this interpretation.[7]"
    chunk = TextChunk(
        chunk_id="terminal:p0001:c0000",
        chunk_index=0,
        text=quote,
        source_spans=[ChunkSourceSpan(
            physical_page=1,
            start_offset=0,
            end_offset=len(quote),
        )],
    )
    service = OllamaService()
    prompts = []

    def fake_chat(system, user, **_kwargs):
        prompts.append((system, user))
        return json.dumps({"items": [{
            "kind": "finding",
            "summary": "The final evidence supports an interpretation.",
            "summary_tw": "最後的證據支持一項詮釋。",
            "quote": quote,
        }]})

    service._chat = fake_chat
    recovered = service._extract_chunk(
        chunk,
        1,
        1,
        LanguageCode.EN,
        target_kinds={"conclusion"},
        general_mode=True,
        terminal_conclusion_pass=True,
    )

    assert recovered == []
    assert "single-target conclusion recovery task" in prompts[0][0]
    assert "SINGLE-TARGET TASK" in prompts[0][1]
    assert 'field MUST be exactly "conclusion"' in prompts[0][1]
    assert "including its original digits, footnote markers, punctuation" in prompts[0][1]
    assert "Prefer a short, structurally complete sentence" in prompts[0][1]


def test_terminal_conclusion_pass_does_not_accept_a_reworded_quote():
    source_quote = "The evidence supports the author's final interpretation.[7]"
    model_quote = "The evidence confirms the author's final interpretation.[7]"
    chunk = TextChunk(
        chunk_id="terminal:p0001:c0000",
        chunk_index=0,
        text=source_quote,
        source_spans=[ChunkSourceSpan(
            physical_page=1,
            start_offset=0,
            end_offset=len(source_quote),
        )],
    )
    service = OllamaService()

    service._chat = lambda *_args, **_kwargs: json.dumps({"items": [{
        "kind": "conclusion",
        "summary": "The evidence supports the author's final interpretation.",
        "summary_tw": "證據支持作者的最終詮釋。",
        "quote": model_quote,
    }]})

    assert service._extract_chunk(
        chunk,
        1,
        1,
        LanguageCode.EN,
        target_kinds={"conclusion"},
        general_mode=True,
        terminal_conclusion_pass=True,
    ) == []
