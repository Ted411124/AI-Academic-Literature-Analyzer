import json

import pytest

from app.models.schemas import DocumentExtractionData, LanguageCode, PageTextItem
from app.services.ollama_service import OllamaService, OllamaServiceError


def _document() -> DocumentExtractionData:
    texts = [
        "Abstract\nThis article examines port trade. Local rulers protected open markets.",
        "Introduction\nThe paper describes competition among traders and coastal states.",
    ]
    pages = [
        PageTextItem(physical_page=index, text=text, char_count=len(text))
        for index, text in enumerate(texts, start=1)
    ]
    return DocumentExtractionData(
        document_id="a" * 32,
        original_filename="source.pdf",
        total_pages=2,
        total_characters=sum(page.char_count for page in pages),
        pages=pages,
        created_at="2026-12-10T00:00:00+00:00",
    )


def _candidate_response(_system: str, user: str, **_kwargs) -> str:
    if "CANDIDATES:" in user:
        return json.dumps({
            "sections": [
                {"index": 0, "title_tw": "摘要"},
                {"index": 1, "title_tw": "導論"},
            ]
        })
    raise AssertionError("Expected verified-item summaries; no extra model call is needed")


def test_outline_summaries_use_only_verified_items_inside_section_ranges():
    service = OllamaService()
    service._chat = _candidate_response
    doc = _document()
    verified_items = [
        {
            "page_number": 1,
            "quote": "This article examines port trade.",
            "summary": "The article examines port trade.",
            "summary_tw": "本文探討港口貿易。",
        },
        {
            "page_number": 2,
            "quote": "The paper describes competition among traders and coastal states.",
            "summary": "The paper describes competition among traders and coastal states.",
            "summary_tw": "本文說明商人與沿海政權之間的競爭。",
        },
    ]

    outline = service._build_outline(
        doc,
        LanguageCode.EN,
        {"page_number": 1, "quote": "This article examines port trade."},
        verified_items=verified_items,
    )

    assert [(item["title"], item["start_page"], item["end_page"]) for item in outline] == [
        ("Abstract", 1, 1),
        ("Introduction", 2, 2),
    ]
    assert outline[0]["summary"]["summary_tw"] == "本文探討港口貿易。"
    assert outline[1]["summary"]["summary_tw"] == "本文說明商人與沿海政權之間的競爭。"
    assert outline[0]["summary"]["evidence"] == [{
        "page_number": 1,
        "original_quote": "This article examines port trade.",
    }]
    assert outline[1]["summary"]["evidence"] == [{
        "page_number": 2,
        "original_quote": "The paper describes competition among traders and coastal states.",
    }]


def test_outline_fallback_summary_requires_exact_quote_from_stated_page():
    service = OllamaService()
    doc = _document()

    def fake_chat(_system: str, user: str, **_kwargs) -> str:
        if "CANDIDATES:" in user:
            return json.dumps({"sections": [{"index": 0, "title_tw": "摘要"}]})
        return json.dumps({
            "summary_original": "The article examines port trade.",
            "summary_tw": "本文探討港口貿易。",
            "page_number": 1,
            "quote": "This article examines port trade.",
        })

    service._chat = fake_chat
    outline = service._build_outline(
        doc,
        LanguageCode.EN,
        {"page_number": 1, "quote": "This article examines port trade."},
        verified_items=[],
    )
    assert outline[0]["summary"]["evidence"][0]["original_quote"] == (
        "This article examines port trade."
    )

    def fabricated_quote(_system: str, user: str, **_kwargs) -> str:
        if "CANDIDATES:" in user:
            return json.dumps({"sections": [{"index": 0, "title_tw": "摘要"}]})
        return json.dumps({
            "summary_original": "A fabricated claim.",
            "summary_tw": "虛構內容。",
            "page_number": 1,
            "quote": "This quote does not occur in the PDF.",
        })

    service._chat = fabricated_quote
    with pytest.raises(OllamaServiceError, match="不是可核對的章節正文依據"):
        service._build_outline(
            doc,
            LanguageCode.EN,
            {"page_number": 1, "quote": "This article examines port trade."},
            verified_items=[],
        )


def test_same_page_section_boundary_does_not_assign_next_section_evidence_backwards():
    text = (
        "Introduction\n"
        "The opening section describes the research question.\n"
        "Methods\n"
        "The methods section describes the sampling procedure."
    )
    page = PageTextItem(physical_page=1, text=text, char_count=len(text))
    doc = DocumentExtractionData(
        document_id="b" * 32,
        original_filename="same-page-sections.pdf",
        total_pages=1,
        total_characters=len(text),
        pages=[page],
        created_at="2026-12-10T00:00:00+00:00",
    )

    service = OllamaService()

    def fake_chat(_system: str, user: str, **_kwargs) -> str:
        if "CANDIDATES:" in user:
            return json.dumps({
                "sections": [
                    {"index": 0, "title_tw": "導論"},
                    {"index": 1, "title_tw": "研究方法"},
                ]
            })
        raise AssertionError("Verified section evidence should avoid a fallback model call")

    service._chat = fake_chat
    verified_items = [
        {
            "page_number": 1,
            "quote": "The opening section describes the research question.",
            "summary": "The opening section describes the research question.",
            "summary_tw": "導論說明研究問題。",
        },
        {
            "page_number": 1,
            "quote": "The methods section describes the sampling procedure.",
            "summary": "The methods section describes the sampling procedure.",
            "summary_tw": "研究方法章說明抽樣程序。",
        },
    ]

    outline = service._build_outline(
        doc,
        LanguageCode.EN,
        {"page_number": 1, "quote": verified_items[0]["quote"]},
        verified_items=verified_items,
    )

    assert [item["title"] for item in outline] == ["Introduction", "Methods"]
    assert outline[0]["summary"]["evidence"] == [{
        "page_number": 1,
        "original_quote": verified_items[0]["quote"],
    }]
    assert outline[1]["summary"]["evidence"] == [{
        "page_number": 1,
        "original_quote": verified_items[1]["quote"],
    }]
    assert outline[0]["subtopics"][0]["evidence"][0]["original_quote"] == verified_items[0]["quote"]
    assert outline[1]["subtopics"][0]["evidence"][0]["original_quote"] == verified_items[1]["quote"]
