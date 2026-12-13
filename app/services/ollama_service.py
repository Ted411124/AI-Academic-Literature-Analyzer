"""Local Ollama-based literature analysis executor."""

import json
import logging
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Optional

from app.models.schemas import (
    AnalysisRequest,
    ChunkSourceSpan,
    DocumentExtractionData,
    LanguageCode,
    TextChunk,
)
from app.services import metadata_service
from app.services.analysis_service import analysis_service
from app.services.chunking_service import ChunkingService


logger = logging.getLogger(__name__)

# Write Ollama diagnostics to a dedicated log file.
diagnostic_log_path = (
    Path(__file__).resolve().parents[2]
    / "logs"
    / "ollama_diagnostics.log"
)
diagnostic_log_path.parent.mkdir(parents=True, exist_ok=True)

if not any(
    getattr(handler, "_ollama_diagnostic_handler", False)
    for handler in logger.handlers
):
    diagnostic_handler = logging.FileHandler(
        diagnostic_log_path,
        encoding="utf-8",
    )
    diagnostic_handler.setLevel(logging.INFO)
    diagnostic_handler.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
        )
    )
    diagnostic_handler._ollama_diagnostic_handler = True
    logger.addHandler(diagnostic_handler)

logger.setLevel(logging.INFO)

_NON_ENGLISH_LEAK_RE = re.compile(
    r"\b(?:l'articolo|gli|della|dalla|nella|degli|ondulazione|ondulação|"
    r"tratta|schiavi|libero|scambio|fonte|contém|portugu[eê]s|"
    r"desenvolvimento|pesquisa|autora|conclui)\b",
    re.IGNORECASE,
)

_LANGUAGE_DISPLAY = {
    LanguageCode.EN: "English",
    LanguageCode.JA: "Japanese",
    LanguageCode.ZH_CN: "Simplified Chinese (output Traditional Chinese in summary_tw)",
    LanguageCode.ZH_TW: "Traditional Chinese",
}


class OllamaServiceError(RuntimeError):
    """Raised when local Ollama analysis cannot produce a usable result."""


def _recover_exact_quote(quote: str, chunk_text: str) -> Optional[str]:
    """Return an exact verbatim substring from chunk_text matching quote, or None."""
    if not isinstance(quote, str) or not quote.strip():
        return None

    normalized_chunk = " ".join(chunk_text.split())
    normalized_quote = " ".join(quote.split())
    if normalized_quote in normalized_chunk:
        return quote

    # Build a regex that tolerates whitespace runs, PDF line-break hyphenation,
    # and curly vs straight apostrophes/quotes while slicing the exact source span.
    tokens = re.findall(r"[A-Za-z0-9\u3040-\u30ff\u3400-\u9fff]+|[^\s\w]", quote)
    if len(tokens) < 4:
        return None

    def escape_token(tok: str) -> str:
        if tok in {"'", "’", "‘"}:
            return r"['’‘]"
        if tok in {'"', "“", "”"}:
            return r'["“”]'
        if tok in {"-", "–", "—"}:
            return r"[-–—]"
        escaped = re.escape(tok)
        if len(tok) >= 4 and tok.isascii() and tok.isalpha():
            # Allow a PDF line-break hyphen inside a word, e.g., econ-\nomy
            parts = [re.escape(ch) for ch in tok]
            return r"(?:-\s*)?".join(parts)
        return escaped

    pattern_str = r"\s*".join(escape_token(tok) for tok in tokens)
    if len(pattern_str) > 4000:
        return None

    try:
        match = re.search(pattern_str, chunk_text)
    except re.error:
        return None

    if match:
        matched = match.group(0).strip()
        if matched and " ".join(matched.split()) in normalized_chunk:
            return matched
    return None


def _contains_cjk(text: str) -> bool:
    return any("\u3400" <= ch <= "\u9fff" or "\u3040" <= ch <= "\u30ff" for ch in text)


def _infer_primary_language(document: DocumentExtractionData) -> tuple[Optional[LanguageCode], Optional[str]]:
    """Return (detected_language, confirmed_title) from review sidecar or bounded detection."""
    review = metadata_service.load_review(document.document_id)
    if review is None:
        review = metadata_service.detect_metadata(document)

    title_val = review.title.value if review and review.title else None
    lang_val = review.detected_language.value if review and review.detected_language else None

    if lang_val is None:
        sample = " ".join(page.text[:1500] for page in document.pages[:4])
        latin = sum(ch.isalpha() and ch.isascii() for ch in sample)
        kana = sum("\u3040" <= ch <= "\u30ff" for ch in sample)
        cjk = sum("\u3400" <= ch <= "\u9fff" for ch in sample)
        if kana >= 4:
            lang_val = LanguageCode.JA
        elif latin >= 80 and latin > (cjk + kana) * 4:
            lang_val = LanguageCode.EN
        elif cjk >= 20:
            trad = sum(ch in metadata_service._TRADITIONAL_ONLY for ch in sample)
            simp = sum(ch in metadata_service._SIMPLIFIED_ONLY for ch in sample)
            lang_val = LanguageCode.ZH_CN if simp > trad else LanguageCode.ZH_TW

    return lang_val, title_val


def _extract_heading_candidates(
    document: DocumentExtractionData,
    general_mode: bool = True,
) -> list[dict[str, Any]]:
    """Scan pages for clean, verbatim section heading candidates."""
    candidates: list[dict[str, Any]] = []
    seen: set[str] = set()
    noise_re = re.compile(
        r"^(?:https?://|doi\s*:|©|page\s+\d+|\d+$|published\s+online|"
        r"the\s+journal\s+of|keywords?\s*:|email\s*:|received\s+\d)",
        re.IGNORECASE,
    )
    author_running_re = re.compile(r"^\d+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4}$")
    journal_running_re = re.compile(r"^The Journal of .+\d+$", re.IGNORECASE)
    metadata_label_re = re.compile(
        r"^(?:title|authors?|publication\s+year|year|keywords?|email)\s*:",
        re.IGNORECASE,
    )
    numbered_re = re.compile(r"^(?:[0-9]+(?:\.[0-9]+)*|[IVX]+)\s*[\.、]?\s*\S+")
    cjk_heading_re = re.compile(r"^(?:[一二三四五六七八九十]+、|第[一二三四五六七八九十百]+[章節]|摘要|緒論|前言|研究背景|研究目的|研究方法|文獻回顧|研究結果|研究發現|討論|結論|參考文獻)")

    for page in document.pages:
        lines: list[tuple[str, int, int, int]] = []
        offset = 0
        for raw_line in page.text.splitlines(keepends=True):
            content = raw_line.rstrip("\r\n")
            leading = len(content) - len(content.lstrip())
            line = content.strip()
            if line:
                lines.append((line, offset + leading, offset + len(content), offset + len(raw_line)))
            offset += len(raw_line)
        for idx, (line, start_offset, end_offset, body_start_offset) in enumerate(lines):
            if len(line) < 3 or len(line) > 95:
                continue
            if line in seen:
                continue
            if noise_re.search(line) or author_running_re.match(line) or journal_running_re.match(line):
                continue
            if general_mode and metadata_label_re.match(line):
                continue
            if line.endswith((".", "。", ",", "，", ";", "；", ":")):
                continue
            # Footnotes usually start with footnote number glued to capitalized text.
            if re.match(r"^\d+[A-Z]", line):
                continue

            words = line.split()
            is_title_like = False
            if line.lower() in {"abstract", "introduction", "methodology", "methods", "discussion", "conclusion", "conclusions", "references", "bibliography"}:
                is_title_like = True
            elif numbered_re.match(line) and len(words) <= 12:
                is_title_like = True
            elif cjk_heading_re.match(line) and len(line) <= 40:
                is_title_like = True
            elif all(w.isascii() for w in words) and 2 <= len(words) <= 10:
                cap_words = sum(
                    1 for w in words
                    if w[0].isupper() or w.lower() in {"in", "on", "of", "and", "the", "for", "to", "as", "at", "by", "from", "with"}
                )
                if cap_words == len(words) and not line[0].islower() and idx > 0:
                    is_title_like = True

            if is_title_like:
                seen.add(line)
                candidates.append({
                    "index": len(candidates),
                    "page": page.physical_page,
                    "title": line,
                    "start_offset": start_offset,
                    "end_offset": end_offset,
                    "body_start_offset": body_start_offset,
                })
                if len(candidates) >= 30:
                    return candidates

    return candidates


class OllamaService:
    """Analyze PDF chunks with a local Ollama chat model."""

    def __init__(
        self,
        model: str = "qwen3.5:4b",
        base_url: str = "http://127.0.0.1:11434",
        chunk_size: int = 3600,
        timeout: int = 600,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.chunk_size = chunk_size
        self.timeout = timeout

    def check_status(self) -> dict[str, Any]:
        """Check local Ollama reachability and model availability."""
        request = urllib.request.Request(f"{self.base_url}/api/tags", method="GET")
        try:
            with urllib.request.urlopen(request, timeout=2.0) as response:
                data = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            return {
                "available": False,
                "model": self.model,
                "model_installed": False,
                "message": f"無法連線至本機 Ollama ({self.base_url})：{exc}",
            }

        models = data.get("models", [])
        names = [
            m.get("name", "")
            for m in models
            if isinstance(m, dict) and isinstance(m.get("name"), str)
        ]
        installed = any(
            name == self.model or name.startswith(f"{self.model}:")
            for name in names
        )
        return {
            "available": True,
            "model": self.model,
            "model_installed": installed,
            "message": (
                f"Ollama 就緒（{self.model}）"
                if installed
                else f"Ollama 已連線，但找不到模型 {self.model}"
            ),
        }

    def _chat(
        self,
        system: str,
        user: str,
        num_predict: int = 1400,
        num_ctx: int = 8192,
    ) -> str:
        last_error: Optional[Exception] = None

        for attempt in range(2):
            effective_predict = num_predict if attempt == 0 else min(num_predict + 600, 3200)
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "format": "json",
                "think": False,
                "stream": False,
                "keep_alive": "5m",
                "options": {
                    "num_ctx": num_ctx,
                    "num_predict": effective_predict,
                    "temperature": 0.15,
                },
            }

            request = urllib.request.Request(
                f"{self.base_url}/api/chat",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json; charset=utf-8"},
                method="POST",
            )

            try:
                with urllib.request.urlopen(
                    request, timeout=self.timeout
                ) as response:
                    result = json.loads(response.read().decode("utf-8"))
            except urllib.error.URLError as exc:
                raise OllamaServiceError(
                    f"無法連接本機 Ollama（請確認 Ollama 已啟動且模型 {self.model} 可用）：{exc}"
                ) from exc
            except (TimeoutError, json.JSONDecodeError) as exc:
                raise OllamaServiceError(
                    f"Ollama 回應逾時或格式錯誤：{exc}"
                ) from exc

            content = result.get("message", {}).get("content")
            if not isinstance(content, str) or not content.strip():
                last_error = OllamaServiceError("Ollama 回傳空白內容。")
                continue

            content = content.strip()
            done_reason = result.get("done_reason", "unknown")
            eval_count = result.get("eval_count", "unknown")
            prompt_eval_count = result.get("prompt_eval_count", "unknown")

            try:
                json.loads(content)
                return content
            except json.JSONDecodeError as exc:
                response_tail = content[-300:].replace("\r", " ").replace("\n", " ")
                last_error = OllamaServiceError(
                    "Ollama 回傳無效 JSON。"
                    f"done_reason={done_reason}, eval_count={eval_count}, "
                    f"prompt_eval_count={prompt_eval_count}, json_error={exc}, "
                    f"tail={response_tail}"
                )
                logger.warning("Retrying Ollama call after malformed JSON: %s", last_error)

        assert last_error is not None
        raise last_error

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        text = content.strip()

        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            result = json.loads(text)
        except json.JSONDecodeError as exc:
            raise OllamaServiceError(
                f"Ollama 回傳的 JSON 無法解析：{exc}"
            ) from exc

        if not isinstance(result, dict):
            raise OllamaServiceError("Ollama 回傳內容不是 JSON 物件。")

        return result

    def _reduce_general_evidence(
        self,
        grouped: dict[str, list[dict[str, Any]]],
    ) -> dict[str, list[dict[str, Any]]]:
        """Hierarchically narrow verified evidence while retaining only source records."""
        reduced: dict[str, list[dict[str, Any]]] = {}
        batch_size = 8
        target_per_batch = 3
        for kind, records in grouped.items():
            current = list(records)
            while len(current) > batch_size:
                next_level: list[dict[str, Any]] = []
                for offset in range(0, len(current), batch_size):
                    batch = current[offset:offset + batch_size]
                    compact = [
                        {
                            "index": index,
                            "page": item["page_number"],
                            "summary_original": item["summary"],
                            "summary_tw": item["summary_tw"],
                            "quote": item["quote"],
                        }
                        for index, item in enumerate(batch)
                    ]
                    user = f"""
EVIDENCE REDUCTION (general analysis only)
Select up to {target_per_batch} records that together preserve distinct, directly stated
information. Prefer coverage across different pages and details; do not infer, rewrite,
combine, or create evidence. Return only indices from this batch. If a record is ambiguous,
do not promote it.

VERIFIED SOURCE RECORDS:
{json.dumps(compact, ensure_ascii=False)}

Return JSON: {{"selected_indices": [0, 2]}}
"""
                    try:
                        response = self._parse_json(
                            self._chat(
                                "Select representative records from verified PDF evidence only. "
                                "Do not generate new claims. Return valid JSON only.",
                                user,
                                num_predict=180,
                                num_ctx=4096,
                            )
                        )
                    except Exception as exc:
                        raise OllamaServiceError(
                            f"一般模式 {kind} 證據分層整理失敗。"
                        ) from exc
                    indices = response.get("selected_indices")
                    if not isinstance(indices, list) or not indices:
                        raise OllamaServiceError(
                            f"一般模式 {kind} 證據分層整理沒有回傳有效來源。"
                        )
                    chosen: list[int] = []
                    for index in indices[:target_per_batch]:
                        if (
                            isinstance(index, int)
                            and not isinstance(index, bool)
                            and 0 <= index < len(batch)
                            and index not in chosen
                        ):
                            chosen.append(index)
                    if not chosen:
                        raise OllamaServiceError(
                            f"一般模式 {kind} 證據分層整理引用了無效來源。"
                        )
                    next_level.extend(batch[index] for index in chosen)
                if len(next_level) >= len(current):
                    raise OllamaServiceError(
                        f"一般模式 {kind} 證據分層整理未能縮小輸入範圍。"
                    )
                current = next_level
            reduced[kind] = current
        return reduced

    def _build_dynamic_glossary(
        self,
        sources: Any,
    ) -> list[dict[str, str]]:
        """Extract source-anchored terminology candidates without outside dictionaries."""
        records: list[dict[str, Any]] = []
        seen_quotes: set[str] = set()
        if isinstance(sources, dict):
            for kind_records in sources.values():
                for item in kind_records:
                    quote = item.get("quote")
                    if not isinstance(quote, str) or quote in seen_quotes:
                        continue
                    seen_quotes.add(quote)
                    records.append({"quote": quote})
                    if len(records) >= 36:
                        break
                if len(records) >= 36:
                    break
        else:
            chunks = list(sources or [])
            if len(chunks) > 16:
                sample_indices = sorted({
                    round(index * (len(chunks) - 1) / 15)
                    for index in range(16)
                })
                chunks = [chunks[index] for index in sample_indices]
            for chunk in chunks:
                quote = str(getattr(chunk, "text", ""))[:500]
                if quote and quote not in seen_quotes:
                    seen_quotes.add(quote)
                    records.append({"quote": quote})
        if not records:
            return []

        compact = [
            {"index": index, "quote": item["quote"]}
            for index, item in enumerate(records)
        ]
        user = f"""
Create a source-derived dynamic glossary from repeated or central terminology in these verified PDF quotes.
Include supported proper names and domain terms when relevant. Give each source term one canonical
Taiwan Traditional Chinese rendering that must be reused throughout this report.
Do not use an external dictionary or add background knowledge. Every original term must be an
exact phrase from the quote at its evidence_index. Return an empty list when no clear glossary
entry is supported.

SOURCE QUOTES:
{json.dumps(compact, ensure_ascii=False)}

Return JSON: {{"terms": [{{"term_original": "source phrase", "term_tw": "繁體中文譯名", "evidence_index": 0}}]}}
"""
        try:
            parsed = self._parse_json(
                self._chat(
                    "Identify source-specific terminology and a consistent Traditional Chinese "
                    "rendering using only the supplied quotes. Return valid JSON only.",
                    user,
                    num_predict=500,
                    num_ctx=4096,
                )
            )
        except Exception as exc:
            logger.info("Dynamic glossary unavailable; continue with source-grounded summaries: %s", exc)
            return []

        terms = parsed.get("terms", [])
        if not isinstance(terms, list):
            return []
        glossary: list[dict[str, str]] = []
        seen_terms: set[str] = set()
        for entry in terms[:12]:
            if not isinstance(entry, dict):
                continue
            original = entry.get("term_original")
            translated = entry.get("term_tw")
            index = entry.get("evidence_index")
            if (
                not isinstance(original, str)
                or not original.strip()
                or not isinstance(translated, str)
                or not translated.strip()
                or not isinstance(index, int)
                or isinstance(index, bool)
                or not 0 <= index < len(records)
            ):
                continue
            normalized_term = " ".join(original.split()).casefold()
            normalized_quote = " ".join(records[index]["quote"].split()).casefold()
            if not normalized_term or normalized_term not in normalized_quote or normalized_term in seen_terms:
                continue
            seen_terms.add(normalized_term)
            glossary.append({
                "term_original": original,
                "term_tw": translated.strip(),
            })
        return glossary

    @staticmethod
    def _apply_glossary_translations(
        text: str,
        glossary: list[dict[str, str]],
    ) -> str:
        """Replace source terms that leaked into Chinese text with canonical translations."""
        result = text
        entries = sorted(
            glossary,
            key=lambda item: len(item.get("term_original", "")),
            reverse=True,
        )
        for entry in entries:
            original = entry.get("term_original", "").strip()
            translated = entry.get("term_tw", "").strip()
            if not original or not translated:
                continue
            pattern = re.escape(original)
            if original[0].isalnum():
                pattern = r"(?<!\w)" + pattern
            if original[-1].isalnum():
                pattern += r"(?!\w)"
            result = re.sub(
                pattern,
                lambda _match, value=translated: value,
                result,
                flags=re.IGNORECASE,
            )
        return re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", result)

    @staticmethod
    def _untranslated_english_tokens(
        text: str,
        glossary: list[dict[str, str]],
    ) -> list[str]:
        """Find Latin words left in Chinese output, except canonical source terms/acronyms."""
        allowed = {
            token.casefold()
            for entry in glossary
            for key in ("term_original", "term_tw")
            for token in re.findall(r"[A-Za-z]{2,}", entry.get(key, ""))
        }
        return [
            token
            for token in re.findall(r"\b[A-Za-z]{2,}\b", text)
            if token.casefold() not in allowed
            and not (token.isupper() and len(token) <= 8)
        ]

    @staticmethod
    def _has_severe_english_run(
        text: str,
        glossary: list[dict[str, str]],
    ) -> bool:
        """Return whether translated text contains four consecutive non-glossary words."""
        candidate = text
        for entry in sorted(
            glossary,
            key=lambda item: len(item.get("term_original", "")),
            reverse=True,
        ):
            for key in ("term_original", "term_tw"):
                term = entry.get(key, "").strip()
                if term:
                    candidate = re.sub(re.escape(term), " ", candidate, flags=re.IGNORECASE)
        candidate = re.sub(r"\b[A-Z]{2,8}\b", " ", candidate)
        return re.search(r"\b[A-Za-z]{2,}\b(?:[\s,;:/-]+\b[A-Za-z]{2,}\b){3,}", candidate) is not None

    def _repair_traditional_chinese_translation(
        self,
        text: str,
        source_context: list[str],
        glossary: list[dict[str, str]],
    ) -> str:
        """Repair one mixed-language translation without adding or changing source claims."""
        system = (
            "You are a constrained Traditional Chinese translation editor. "
            "Rewrite only the supplied existing translation, preserving its claims and scope. "
            "Do not add facts, explanations, or outside knowledge. Return valid JSON only."
        )
        user = f"""
Rewrite the existing translation as fluent Taiwan Traditional Chinese.
Translate ordinary English adverbs, verbs, and other non-glossary English words instead of
leaving them mixed into the Chinese sentence. Use the exact canonical term_tw for every glossary
term_original. Preserve the existing meaning, do not add or remove claims, and keep any all-capital
acronym only when it is part of the existing translation or glossary.

EXISTING TRANSLATION:
{text}

SOURCE CONTEXT (for meaning only; do not add any content not already in the translation):
{json.dumps(source_context, ensure_ascii=False)}

DYNAMIC GLOSSARY:
{json.dumps(glossary, ensure_ascii=False)}

Return JSON: {{"text": "繁體中文修訂句"}}
"""
        try:
            parsed = self._parse_json(
                self._chat(system, user, num_predict=400, num_ctx=4096)
            )
        except Exception as exc:
            logger.warning(
                "Traditional Chinese translation repair failed; keeping existing text (%s)",
                type(exc).__name__,
            )
            return text

        repaired = parsed.get("text")
        if not isinstance(repaired, str) or not repaired.strip():
            logger.warning("Traditional Chinese translation repair returned no usable text; keeping existing text")
            return text
        repaired = self._apply_glossary_translations(repaired.strip(), glossary)
        remaining = self._untranslated_english_tokens(repaired, glossary)
        if remaining:
            logger.warning(
                "Traditional Chinese translation still contains unresolved Latin tokens; keeping text (%s tokens)",
                len(remaining),
            )
        return repaired

    def _polish_general_translations(
        self,
        report: dict[str, Any],
        glossary: list[dict[str, str]],
    ) -> dict[str, Any]:
        """Apply one glossary and reject/retry mixed-language General-mode text fields."""
        translation_keys = {
            "summary_tw", "topic_tw", "label_tw", "title_tw", "paper_title_tw",
        }
        source_keys = {"summary_original", "label_original", "title", "original_quote"}

        def has_severe_translation_leak(value: Any) -> bool:
            if isinstance(value, dict):
                return any(
                    self._has_severe_english_run(child, glossary)
                    for key, child in value.items()
                    if key in translation_keys and isinstance(child, str)
                ) or any(
                    has_severe_translation_leak(child)
                    for key, child in value.items()
                    if key not in translation_keys
                )
            if isinstance(value, list):
                return any(has_severe_translation_leak(child) for child in value)
            return False

        def visit(value: Any, inherited_context: list[str]) -> None:
            if isinstance(value, dict):
                context = list(inherited_context)
                for key in source_keys:
                    candidate = value.get(key)
                    if isinstance(candidate, str) and candidate.strip():
                        context.append(candidate.strip())
                evidence = value.get("evidence")
                if isinstance(evidence, list):
                    context.extend(
                        item["original_quote"].strip()
                        for item in evidence
                        if isinstance(item, dict)
                        and isinstance(item.get("original_quote"), str)
                        and item["original_quote"].strip()
                    )

                for key, child in value.items():
                    if key in translation_keys and isinstance(child, str) and child.strip():
                        polished = self._apply_glossary_translations(child.strip(), glossary)
                        if self._untranslated_english_tokens(polished, glossary):
                            polished = self._repair_traditional_chinese_translation(
                                polished,
                                context,
                                glossary,
                            )
                        value[key] = polished
                    else:
                        visit(child, context)

                for key, minimum_remaining in (("subtopics", 1), ("key_points", 5)):
                    items = value.get(key)
                    if not isinstance(items, list):
                        continue
                    retained = [item for item in items if not has_severe_translation_leak(item)]
                    if len(retained) >= minimum_remaining and len(retained) < len(items):
                        logger.warning(
                            "Filtered %s severely mixed-language optional item(s) from %s",
                            len(items) - len(retained),
                            key,
                        )
                        value[key] = retained
                    elif any(has_severe_translation_leak(item) for item in items):
                        logger.warning(
                            "Keeping severely mixed-language item(s) in %s to preserve required report content",
                            key,
                        )
            elif isinstance(value, list):
                for child in value:
                    visit(child, inherited_context)

        visit(report, [])
        return report

    def _extract_chunk(
        self,
        chunk: Any,
        chunk_number: int,
        total_chunks: int,
        primary_language: Optional[LanguageCode],
        target_kinds: set[str] | None = None,
        general_mode: bool = False,
        glossary: Optional[list[dict[str, str]]] = None,
        terminal_conclusion_pass: bool = False,
    ) -> list[dict[str, Any]]:
        lang_name = _LANGUAGE_DISPLAY.get(
            primary_language, "the primary language of the paper's main academic text"
        )
        is_chinese = primary_language in {LanguageCode.ZH_CN, LanguageCode.ZH_TW}
        system = (
            "You are an academic literature analysis assistant. "
            "Use only the supplied PDF text. Never use outside knowledge. "
            "Do not invent facts, quotations, or page numbers. "
            "Return valid JSON only. "
            f"The primary language of this paper is {lang_name}. "
            "The summary field MUST be written strictly in that primary language, "
            "never switching to Italian, Portuguese, French, Spanish, or another language "
            "because of a quotation, title, or footnote. "
            "The summary_tw field MUST always use natural Traditional Chinese as used in Taiwan. "
            "Never use Simplified Chinese characters."
        )
        general_constraints = ""
        if general_mode:
            general_constraints = (
                " Before summarizing an event or mechanism, identify the grammatical subject/actor, "
                "the stated action or relationship, the affected entity, any expressly stated "
                "enabling factor, and the direction of any expressly stated causal relation. "
                "Do not invent an opponent, cause, or causal direction when the text does not state one; "
                "if the relation is ambiguous, preserve a neutral description or omit the claim. "
                "Classify a source, sample, or method as methodology/content unless the author "
                "explicitly acknowledges it as a limitation."
            )
            system += general_constraints
        if terminal_conclusion_pass:
            system += (
                " This is a single-target conclusion recovery task: return only the author's "
                "explicit final synthesis as kind=conclusion, with one or two exact source "
                "sentence quotations, or an empty items array when no such evidence exists. "
                "Preserve source digits, footnote markers, punctuation, and line-break hyphens."
            )

        diagnostic_pass = (
            "terminal_conclusion_recovery"
            if terminal_conclusion_pass
            else "supplemental" if target_kinds else "primary"
        )
        kind_focus = ""
        if target_kinds and not terminal_conclusion_pass:
            kind_focus = (
                "SUPPLEMENTAL EXTRACTION: Focus ONLY on these missing categories: "
                + ", ".join(sorted(target_kinds))
                + ". Return an empty items array if this segment does not "
                + "contain directly supported information for them. "
                + "Do not output any other category."
            )
        if terminal_conclusion_pass:
            kind_focus = (
                "TERMINAL CONCLUSION RECOVERY — SINGLE-TARGET TASK. Inspect only the "
                "supplied final-body text. The author's closing synthesis may appear "
                "under a thematic heading; it need not be titled Conclusion. Extract "
                "one or two complete source sentences only when they directly express "
                "the author's own final synthesis, final judgment, or contribution. "
                "For every returned item, the kind MUST be exactly conclusion. Do not "
                "return background, objective, method, finding, argument, or limitation. "
                "Do not treat reference entries, citation lists, or another person's "
                "quoted claim as the author's conclusion. If no directly supported "
                "conclusion sentence appears, return {\"items\": []}."
            )

        summary_instruction = (
            "One concise sentence in Taiwan Traditional Chinese"
            if is_chinese
            else f"One concise sentence strictly in {lang_name}"
        )

        output_kind = "conclusion" if terminal_conclusion_pass else "background"
        item_count_instruction = (
            "Extract 1 or 2 complete conclusion sentences when directly supported; "
            "otherwise return {\"items\": []}."
            if terminal_conclusion_pass
            else "Extract 0 to 4 high-value items. Do not force items if evidence is absent; "
            "return {\"items\": []} if nothing useful is present."
        )
        category_instruction = (
            'The "kind" field MUST be exactly "conclusion" for every item.'
            if terminal_conclusion_pass
            else 'The "kind" field MUST be exactly ONE of: background, objective, method, finding, argument, conclusion, limitation.'
        )
        quote_instruction = (
            'Copy one complete, continuous source sentence exactly as it appears in SEGMENT, '
            'including its original digits, footnote markers, punctuation, and line-break '
            'hyphens. Do not paraphrase, repair, merge, or remove any characters. Prefer a '
            'short, structurally complete sentence without complex footnote markers when '
            'another equally direct sentence is available; if a marker is part of the chosen '
            'sentence, preserve it exactly.'
            if terminal_conclusion_pass
            else 'The "quote" MUST be copied verbatim and continuously from SEGMENT (including line-break hyphens if present in SEGMENT). Keep quotes focused (1 to 3 sentences) and distinctive.'
        )

        user = f"""
Analyze this PDF text segment (segment {chunk_number}/{total_chunks}, physical page {chunk.source_spans[0].physical_page}).

{kind_focus}
{"In Traditional Chinese fields, use each glossary term_tw as the one canonical rendering whenever its term_original occurs. Translate all other ordinary English words; do not leave English adverbs or verbs mixed into Chinese. " + json.dumps(glossary or [], ensure_ascii=False) if general_mode else ""}

Return this JSON structure:
{{
  "items": [
    {{
      "kind": "{output_kind}",
      "summary": "{summary_instruction}",
      "summary_tw": "使用台灣繁體中文撰寫的一句精簡學術摘要",
      "quote": "An exact continuous substring copied verbatim from SEGMENT"
    }}
  ]
}}

Strict Classification & Grounding Rules:
- Extract only information directly supported by SEGMENT. {item_count_instruction}
- {category_instruction}
- In this recovery pass, include only the author's own final synthesis; a thematic final-section heading is valid context, but is not itself evidence.
- If the text does not state a conclusion, return {{"items": []}} rather than inferring one from earlier sections.
- Category definitions:
  - background: historical context, prior scholarly debate, or the problem motivating the paper.
  - objective: what the PAPER'S AUTHOR explicitly states they examine, investigate, explain, or aim to show (e.g., "This article examines...", "I illuminate...", "本研究旨在...").
    NEVER mistake the goals, plans, or intentions of historical figures, armies, governments, or companies for the author's research objective.
  - method: primary sources, archival documents, datasets, case studies, or analytical procedures that the AUTHOR uses (e.g., "I rely on...", "Using records in...", "本文採用...").
    NEVER classify a bare footnote/bibliography citation list alone as method unless the text states the author uses or analyzes those materials.
  - finding: concrete empirical or historical results discovered through the study (distinct from background).
  - argument: the author's central claim, thesis, or scholarly interpretation (e.g., "I argue that...").
  - conclusion: the author's final judgment, synthesis of findings, or overarching takeaway/implications.
    NEVER classify a quoted opinion of a historical actor or another scholar as the author's conclusion unless the author endorses it as their own conclusion.
  - limitation: a limitation explicitly acknowledged by the author regarding their own study (NOT merely criticizing another scholar's work). Do NOT infer unstated limitations.
- Language rules:
  - "summary" MUST stay in {lang_name}.
  - "summary_tw" MUST be natural Taiwan Traditional Chinese (繁體中文).
- Quotation rules:
- {quote_instruction}

SEGMENT:
{chunk.text}
"""
        result = self._parse_json(
            self._chat(system, user, num_predict=1500)
        )

        items = result.get("items", [])
        if not isinstance(items, list):
            raise OllamaServiceError(
                f"第 {chunk_number} 段的 items 格式錯誤。"
            )

        span = chunk.source_spans[0]
        verified = []

        kind_counts: dict[str, int] = {}
        non_dict_count = 0
        empty_quote_count = 0
        unmatched_quote_count = 0
        empty_summary_count = 0
        empty_summary_tw_count = 0
        lang_rejected_count = 0
        target_kind_rejected_count = 0

        for item in items:
            if not isinstance(item, dict):
                non_dict_count += 1
                continue

            raw_kind = str(item.get("kind", "other")).strip().lower()
            kind_counts[raw_kind] = kind_counts.get(raw_kind, 0) + 1

            if terminal_conclusion_pass and raw_kind != "conclusion":
                target_kind_rejected_count += 1
                continue

            summary = item.get("summary")
            summary_tw = item.get("summary_tw")

            if not isinstance(summary, str) or not summary.strip():
                empty_summary_count += 1
                continue
            if not isinstance(summary_tw, str) or not summary_tw.strip():
                empty_summary_tw_count += 1
                continue

            summary = summary.strip()
            summary_tw = summary_tw.strip()

            if primary_language == LanguageCode.EN:
                if _contains_cjk(summary) or _NON_ENGLISH_LEAK_RE.search(summary):
                    lang_rejected_count += 1
                    continue

            quote = item.get("quote")
            if not isinstance(quote, str) or not quote.strip():
                empty_quote_count += 1
                continue

            recovered_quote = _recover_exact_quote(quote, chunk.text)
            if recovered_quote is None:
                unmatched_quote_count += 1
                continue

            verified.append({
                "kind": raw_kind,
                "summary": summary,
                "summary_tw": summary_tw,
                "quote": recovered_quote,
                "page_number": span.physical_page,
                "start_offset": span.start_offset,
                "end_offset": span.end_offset,
                "chunk_id": chunk.chunk_id,
            })

        logger.info(
            "[OLLAMA_DIAG] pass=%s chunk=%s/%s raw_items=%s kinds=%s "
            "non_dict=%s empty_quote=%s unmatched_quote=%s "
            "empty_summary=%s empty_summary_tw=%s lang_rejected=%s "
            "target_kind_rejected=%s verified=%s",
            diagnostic_pass,
            chunk_number,
            total_chunks,
            len(items),
            kind_counts,
            non_dict_count,
            empty_quote_count,
            unmatched_quote_count,
            empty_summary_count,
            empty_summary_tw_count,
            lang_rejected_count,
            target_kind_rejected_count,
            len(verified),
        )

        return verified

    def _build_outline(
        self,
        document: DocumentExtractionData,
        primary_language: Optional[LanguageCode],
        fallback_item: dict[str, Any],
        verified_items: Optional[list[dict[str, Any]]] = None,
        general_mode: bool = True,
        glossary: Optional[list[dict[str, str]]] = None,
    ) -> list[dict[str, Any]]:
        candidates = _extract_heading_candidates(document, general_mode=general_mode)
        is_zh_tw = primary_language == LanguageCode.ZH_TW

        selected: list[dict[str, Any]] = []
        if candidates:
            system = (
                "You are an academic document structure assistant. "
                "Select only genuine major section headings from the provided candidate list. "
                "Never invent headings or page numbers. Return valid JSON only."
            )
            user = f"""
Below are candidate section headings detected in an academic paper (total pages: {document.total_pages}).
Select 2 to 10 main article sections in reading order (ignore running headers, author names, or footnotes).
For each selected index, provide its natural Taiwan Traditional Chinese title ("title_tw").
Use the dynamic glossary's exact term_tw as the single canonical rendering whenever term_original occurs.
Translate ordinary English words completely in title_tw; do not leave mixed-language fragments.
Do not add terms that are not in the supplied source candidates or glossary.

DYNAMIC GLOSSARY:
{json.dumps(glossary or [], ensure_ascii=False)}

CANDIDATES:
{json.dumps(candidates, ensure_ascii=False)}

Return JSON:
{{
  "sections": [
    {{"index": 0, "title_tw": "摘要"}}
  ]
}}
"""
            try:
                parsed = self._parse_json(self._chat(system, user, num_predict=800))
                raw_sections = parsed.get("sections", [])
                if isinstance(raw_sections, list):
                    seen_indices: set[int] = set()
                    for entry in raw_sections:
                        if not isinstance(entry, dict):
                            continue
                        idx = entry.get("index")
                        if not isinstance(idx, int) or idx < 0 or idx >= len(candidates):
                            continue
                        if idx in seen_indices:
                            continue
                        seen_indices.add(idx)
                        cand = candidates[idx]
                        title_tw = str(entry.get("title_tw") or "").strip() or cand["title"]
                        selected.append({
                            "title": cand["title"],
                            "title_tw": None if is_zh_tw else title_tw,
                            "page": cand["page"],
                            "start_offset": cand["start_offset"],
                            "body_start_offset": cand["body_start_offset"],
                        })
            except Exception as exc:
                logger.warning("Outline extraction fallback triggered: %s", exc)

        if not selected and candidates:
            selected = [
                {
                    "title": cand["title"],
                    "title_tw": None if is_zh_tw else cand["title"],
                    "page": cand["page"],
                    "start_offset": cand["start_offset"],
                    "body_start_offset": cand["body_start_offset"],
                }
                for cand in candidates[:8]
            ]

        if selected:
            selected.sort(
                key=(lambda item: (item["page"], item["start_offset"]))
                if general_mode
                else (lambda item: item["page"])
            )
            outline: list[dict[str, Any]] = []
            for idx, item in enumerate(selected):
                start_page = item["page"]
                next_item = selected[idx + 1] if idx + 1 < len(selected) else None
                end_page = document.total_pages
                if next_item and general_mode:
                    next_page_text = document.pages[next_item["page"] - 1].text
                    boundary_has_preceding_body = bool(
                        next_page_text[:next_item["start_offset"]].strip()
                    )
                    end_page = (
                        next_item["page"]
                        if next_item["page"] == start_page or boundary_has_preceding_body
                        else max(start_page, next_item["page"] - 1)
                    )
                elif next_item:
                    end_page = max(
                        start_page,
                        next_item["page"] - 1
                        if next_item["page"] > start_page
                        else start_page,
                    )
                page_bounds: dict[int, tuple[int, int]] = {}
                for page in (document.pages if general_mode else []):
                    if not start_page <= page.physical_page <= end_page:
                        continue
                    lower = item["body_start_offset"] if page.physical_page == start_page else 0
                    upper = len(page.text)
                    if next_item and page.physical_page == next_item["page"]:
                        upper = next_item["start_offset"]
                    if lower <= upper:
                        page_bounds[page.physical_page] = (lower, upper)
                section = {
                    "section_id": f"outline_section_{idx + 1}",
                    "title": item["title"],
                    "title_tw": item["title_tw"],
                    "start_page": start_page,
                    "end_page": end_page,
                    "evidence": [
                        {
                            "page_number": start_page,
                            "original_quote": item["title"],
                        }
                    ],
                    "_page_bounds": page_bounds,
                }
                summary_bundle = self._build_outline_summary(
                    document=document,
                    section=section,
                    primary_language=primary_language,
                    verified_items=verified_items or [],
                    general_mode=general_mode,
                    glossary=glossary,
                )
                section["summary"] = {
                    key: value for key, value in summary_bundle.items()
                    if key != "_subtopics"
                }
                section["subtopics"] = (
                    summary_bundle.get("_subtopics", []) if general_mode else []
                )
                section.pop("_page_bounds", None)
                outline.append(section)
            return outline

        if general_mode:
            # Do not invent a section title when no source heading can be identified.
            return []
        section = {
            "section_id": "article_overview",
            "title": "Article overview",
            "title_tw": None if is_zh_tw else "全文概覽",
            "start_page": 1,
            "end_page": document.total_pages,
            "evidence": [{
                "page_number": fallback_item["page_number"],
                "original_quote": fallback_item["quote"],
            }],
        }
        summary_bundle = self._build_outline_summary(
            document=document,
            section=section,
            primary_language=primary_language,
            verified_items=verified_items or [],
            general_mode=False,
        )
        section["summary"] = {
            key: value for key, value in summary_bundle.items()
            if key != "_subtopics"
        }
        return [section]

    @staticmethod
    def _terminal_body_chunks(
        document: DocumentExtractionData,
        chunks: list[Any],
    ) -> list[Any]:
        """Select exact chunks from the final 20% of body pages, before references."""
        reference_heading = re.compile(
            r"^(?:references?|bibliography|works\s+cited|literature\s+cited|"
            r"參考文獻|參考書目|引用文獻|文獻列表|"
            r"参考文献|参考书目|引用文献|文献列表|文献一覧)$",
            re.IGNORECASE,
        )
        numbered_heading = re.compile(r"^(?:(?:\d+(?:\.\d+)*)|[IVXLCDM]+)[.)、:]?\s*", re.I)
        reference_boundary: tuple[int, int] | None = None

        for page in reversed(document.pages):
            lines = []
            offset = 0
            for raw_line in page.text.splitlines(keepends=True):
                leading = len(raw_line) - len(raw_line.lstrip())
                line = raw_line.strip()
                if line:
                    lines.append((line, offset + leading))
                offset += len(raw_line)
            for line, line_offset in reversed(lines):
                normalized = numbered_heading.sub("", line).strip()
                if reference_heading.fullmatch(normalized):
                    reference_boundary = (page.physical_page, line_offset)
                    break
            if reference_boundary:
                break

        page_text = {page.physical_page: page.text for page in document.pages}
        body_pages: list[int] = []
        for page in document.pages:
            end_offset = len(page.text)
            if reference_boundary:
                ref_page, ref_offset = reference_boundary
                if page.physical_page > ref_page:
                    continue
                if page.physical_page == ref_page:
                    end_offset = ref_offset
            if page.text[:end_offset].strip():
                body_pages.append(page.physical_page)

        if not body_pages:
            return []

        terminal_page_count = max(1, (len(body_pages) + 4) // 5)
        terminal_pages = set(body_pages[-terminal_page_count:])
        selected: list[Any] = []

        for chunk in chunks:
            if len(chunk.source_spans) != 1:
                continue
            span = chunk.source_spans[0]
            if span.physical_page not in terminal_pages:
                continue

            if reference_boundary and span.physical_page == reference_boundary[0]:
                ref_offset = reference_boundary[1]
                if span.start_offset >= ref_offset:
                    continue
                if span.end_offset > ref_offset:
                    clipped_text = page_text[span.physical_page][span.start_offset:ref_offset]
                    if not clipped_text.strip():
                        continue
                    selected.append(TextChunk(
                        chunk_id=f"{chunk.chunk_id}:before-references",
                        chunk_index=chunk.chunk_index,
                        text=clipped_text,
                        source_spans=[ChunkSourceSpan(
                            physical_page=span.physical_page,
                            start_offset=span.start_offset,
                            end_offset=ref_offset,
                        )],
                    ))
                    continue
            selected.append(chunk)

        return selected

    def _recover_terminal_conclusion(
        self,
        document: DocumentExtractionData,
        chunks: list[Any],
        primary_language: Optional[LanguageCode],
        glossary: list[dict[str, str]],
    ) -> list[dict[str, Any]]:
        """Make one bounded, source-verified conclusion recovery pass in General mode."""
        terminal_chunks = self._terminal_body_chunks(document, chunks)
        logger.info(
            "[OLLAMA_DIAG] pass=terminal_conclusion_recovery candidates=%s pages=%s",
            len(terminal_chunks),
            sorted({chunk.source_spans[0].physical_page for chunk in terminal_chunks}),
        )
        for chunk in reversed(terminal_chunks):
            analysis_service.set_progress(
                document.document_id,
                "conclusion_recovery",
                "主要抽取未找到結論證據，正在檢查正文結尾段落…",
            )
            recovered = self._extract_chunk(
                chunk,
                chunk.chunk_index + 1,
                len(chunks),
                primary_language=primary_language,
                target_kinds={"conclusion"},
                general_mode=True,
                glossary=glossary,
                terminal_conclusion_pass=True,
            )
            if any(item.get("kind") == "conclusion" for item in recovered):
                logger.info(
                    "[OLLAMA_DIAG] pass=terminal_conclusion_recovery result=verified page=%s",
                    chunk.source_spans[0].physical_page,
                )
                return recovered
        logger.info(
            "[OLLAMA_DIAG] pass=terminal_conclusion_recovery result=no_verified_conclusion"
        )
        return []

    def _build_outline_summary(
        self,
        document: DocumentExtractionData,
        section: dict[str, Any],
        primary_language: Optional[LanguageCode],
        verified_items: list[dict[str, Any]],
        general_mode: bool = True,
        glossary: Optional[list[dict[str, str]]] = None,
    ) -> dict[str, Any]:
        """Build a chapter summary only from evidence within that chapter's page range."""
        start_page = section["start_page"]
        end_page = section["end_page"]
        page_bounds = section.get("_page_bounds")
        page_texts = {
            page.physical_page: page.text[
                page_bounds.get(page.physical_page, (0, len(page.text)))[0]:
                page_bounds.get(page.physical_page, (0, len(page.text)))[1]
            ]
            for page in document.pages
            if start_page <= page.physical_page <= end_page
        }

        def quote_belongs_to_section(page_number: int, quote: str) -> bool:
            page = next(
                (item for item in document.pages if item.physical_page == page_number),
                None,
            )
            if page is None:
                return False
            recovered = _recover_exact_quote(quote, page.text)
            if recovered is None or page.text.count(recovered) != 1:
                return False
            bounds = (page_bounds or {}).get(page_number, (0, len(page.text)))
            position = page.text.find(recovered)
            return bounds[0] <= position and position + len(recovered) <= bounds[1]

        selected: list[dict[str, Any]] = []
        seen: set[tuple[int, str]] = set()
        seen_summaries: set[tuple[str, str]] = set()
        for item in sorted(verified_items, key=lambda value: value["page_number"]):
            page_number = item.get("page_number")
            quote = item.get("quote")
            if (
                not isinstance(page_number, int)
                or isinstance(page_number, bool)
                or not start_page <= page_number <= end_page
                or not isinstance(quote, str)
                or (general_mode and not quote_belongs_to_section(page_number, quote))
            ):
                continue
            key = (page_number, quote)
            if key in seen:
                continue
            if not isinstance(item.get("summary_tw"), str) or not item["summary_tw"].strip():
                continue
            summary_key = (
                item["summary_tw"].strip(),
                str(item.get("summary") or "").strip(),
            )
            if summary_key in seen_summaries:
                continue
            seen.add(key)
            seen_summaries.add(summary_key)
            selected.append(item)
            if len(selected) == 3:
                break

        is_foreign = primary_language in {LanguageCode.EN, LanguageCode.JA}
        if selected:
            summary_tw = "；".join(item["summary_tw"].strip() for item in selected)
            summary_original = (
                " ".join(
                    item["summary"].strip()
                    for item in selected
                    if isinstance(item.get("summary"), str) and item["summary"].strip()
                )
                if is_foreign
                else None
            )
            if is_foreign and not summary_original:
                raise OllamaServiceError(
                    f"章節「{section['title']}」缺少原文語言摘要，無法建立雙語大綱。"
                )
            if primary_language == LanguageCode.EN and (
                _contains_cjk(summary_original or "")
                or _NON_ENGLISH_LEAK_RE.search(summary_original or "")
            ):
                raise OllamaServiceError(
                    f"章節「{section['title']}」的原文語言摘要不符合英文文件語言規則。"
                )
            evidence = [
                {
                    "page_number": item["page_number"],
                    "original_quote": item["quote"],
                }
                for item in selected
            ]
        else:
            # A chapter with no previously verified analysis item gets a bounded,
            # chapter-local summary. The model may propose a quote, but only an
            # exact recoverable quote from its stated source page is accepted.
            excerpt_parts: list[str] = []
            remaining = 6000
            for page_number in sorted(page_texts):
                if remaining <= 0:
                    break
                page_lines = page_texts[page_number].splitlines()
                section_titles = {
                    " ".join(str(value or "").split()).casefold()
                    for value in (section.get("title"), section.get("title_tw"))
                }
                body_text = "\n".join(
                    line for line in page_lines
                    if " ".join(line.split()).casefold() not in section_titles
                )
                excerpt = body_text[:remaining]
                if excerpt:
                    excerpt_parts.append(
                        f"[PHYSICAL_PAGE {page_number}]\n{excerpt}"
                    )
                    remaining -= len(excerpt)
            if not excerpt_parts:
                raise OllamaServiceError(
                    f"章節「{section['title']}」沒有可供摘要及核對的 PDF 文字。"
                )

            lang_name = _LANGUAGE_DISPLAY.get(primary_language, "the paper's primary language")
            system = (
                "Summarize only the supplied chapter excerpt from the source PDF. "
                "Do not add outside knowledge, recommendations, or claims. "
                "Return valid JSON only."
            )
            user = f"""
Summarize this article section, titled {section['title']!r}, in one concise sentence.
Use only the text below. Keep summary_original in {lang_name} and summary_tw in Taiwan Traditional Chinese.
Use each glossary term_tw exactly and consistently whenever term_original occurs. Translate ordinary
English words completely in summary_tw; do not leave mixed-language fragments or add claims.
DYNAMIC GLOSSARY:
{json.dumps(glossary or [], ensure_ascii=False)}
Return one exact continuous quote from the section body and its physical page number.
The quote must directly support the summary. Do not quote the section title, a running
header, a caption, or a reference entry as evidence for a content summary.

Return JSON:
{{"summary_original": "...", "summary_tw": "...", "page_number": 1, "quote": "..."}}

CHAPTER EXCERPT:
{chr(10).join(excerpt_parts)}
"""
            try:
                result = self._parse_json(self._chat(system, user, num_predict=500))
            except Exception as exc:
                raise OllamaServiceError(
                    f"章節「{section['title']}」摘要未能產生或解析。"
                ) from exc

            page_number = result.get("page_number")
            quote = result.get("quote")
            summary_tw = result.get("summary_tw")
            summary_original = result.get("summary_original")
            if (
                not isinstance(page_number, int)
                or isinstance(page_number, bool)
                or page_number not in page_texts
                or not isinstance(quote, str)
                or not isinstance(summary_tw, str)
                or not summary_tw.strip()
            ):
                raise OllamaServiceError(
                    f"章節「{section['title']}」摘要欄位或原文頁碼無效。"
                )
            exact_quote = _recover_exact_quote(quote, page_texts[page_number])
            normalized_quote = " ".join((exact_quote or "").split()).casefold()
            normalized_titles = {
                " ".join(str(value or "").split()).casefold()
                for value in (section.get("title"), section.get("title_tw"))
            }
            if exact_quote is None or normalized_quote in normalized_titles:
                raise OllamaServiceError(
                    f"章節「{section['title']}」摘要引句不是可核對的章節正文依據。"
                )
            if is_foreign and (not isinstance(summary_original, str) or not summary_original.strip()):
                raise OllamaServiceError(
                    f"章節「{section['title']}」缺少原文語言摘要。"
                )
            if primary_language == LanguageCode.EN and (
                _contains_cjk(summary_original or "")
                or _NON_ENGLISH_LEAK_RE.search(summary_original or "")
            ):
                raise OllamaServiceError(
                    f"章節「{section['title']}」的原文語言摘要不符合英文文件語言規則。"
                )
            summary_original = summary_original.strip() if is_foreign else None
            evidence = [{
                "page_number": page_number,
                "original_quote": exact_quote,
            }]

        return {
            "statement_id": f"{section['section_id']}_summary",
            "summary_tw": summary_tw,
            "summary_original": summary_original,
            "status": "supported",
            "source": "pdf_recognition",
            "evidence": evidence,
            "_subtopics": [
                {
                    "statement_id": f"{section['section_id']}_subtopic_{index}",
                    "summary_tw": item["summary_tw"].strip(),
                    "summary_original": (
                        item["summary"].strip()
                        if is_foreign and isinstance(item.get("summary"), str)
                        else None
                    ),
                    "status": "supported",
                    "source": "pdf_recognition",
                    "evidence": [{
                        "page_number": item["page_number"],
                        "original_quote": item["quote"],
                    }],
                }
                for index, item in enumerate(selected[:3], start=1)
            ],
        }

    def _synthesize_sections(
        self,
        grouped: dict[str, list[dict[str, Any]]],
        primary_language: Optional[LanguageCode],
        paper_title: Optional[str],
        general_mode: bool = False,
        glossary: Optional[list[dict[str, str]]] = None,
    ) -> dict[str, Any]:
        """Synthesize each of the 6 core sections and mind map sub-nodes from verified items."""
        section_order = [
            ("research_background", "background"),
            ("research_objectives", "objective"),
            ("methodology", "method"),
            ("research_findings", "finding"),
            ("core_arguments", "argument"),
            ("conclusion", "conclusion"),
        ]

        # Build a compact, diverse pool of verified evidence items (prioritizing
        # early pages for objectives/methods and late pages for conclusion).
        pool: list[dict[str, Any]] = []
        seen_quotes: set[str] = set()

        def add_candidates(items: list[dict[str, Any]], limit: int, reverse_pages: bool = False) -> None:
            ordered = sorted(items, key=lambda x: x["page_number"], reverse=reverse_pages)
            added = 0
            for item in ordered:
                if item["quote"] in seen_quotes:
                    continue
                seen_quotes.add(item["quote"])
                pool.append(item)
                added += 1
                if added >= limit:
                    break

        add_candidates(grouped["research_background"], 5)
        add_candidates(grouped["research_objectives"], 6)
        add_candidates(grouped["methodology"], 6)
        add_candidates(grouped["research_findings"], 6)
        add_candidates(grouped["core_arguments"], 6)
        add_candidates(grouped["conclusion"], 6, reverse_pages=True)

        compact_pool = [
            {
                "index": idx,
                "kind": item["kind"],
                "page": item["page_number"],
                "summary": item["summary"],
                "summary_tw": item["summary_tw"],
            }
            for idx, item in enumerate(pool)
        ]

        lang_name = _LANGUAGE_DISPLAY.get(primary_language, "the paper's primary language")
        is_chinese = primary_language in {LanguageCode.ZH_CN, LanguageCode.ZH_TW}
        hierarchy_instruction = (
            "For general analysis only, keep each six-branch second-level label to the category name; "
            "put concrete details in third-level children, each tied to a selected evidence record. "
            "Do not invent evidence, measurements, dates, actors, or causal links."
            if general_mode
            else ""
        )

        system = (
            "You are an academic synthesis assistant. "
            "Use ONLY the verified evidence items provided below. "
            "Never introduce outside facts or invent claims. "
            f"Write every 'summary' strictly in {lang_name}. "
            "Write every 'summary_tw' and 'label_tw' in natural Taiwan Traditional Chinese. "
            "Return valid JSON only."
        )

        user = f"""
Paper title: {paper_title or 'Unknown'}

{"Use each glossary term_tw exactly and consistently whenever term_original occurs. Translate ordinary English words completely in every Traditional Chinese field; do not leave mixed-language fragments or add claims: " + json.dumps(glossary or [], ensure_ascii=False) if general_mode else ""}

Verified evidence records:
{json.dumps(compact_pool, ensure_ascii=False)}

Synthesize the 6 academic analysis sections using ONLY the evidence indices above.
{hierarchy_instruction}
For each section:
- Select 1 to 3 "evidence_indices" that best represent the author's true position for that section:
  * research_objectives: prefer author-stated goals/aims (NOT historical actors' goals).
  * methodology: prefer author's actual primary sources, data, or analytical methods (NOT bare citations).
  * research_findings: concrete empirical/historical discoveries.
  * core_arguments: the author's main thesis/interpretation (distinct from findings).
  * conclusion: the author's own final judgment/synthesis (prefer later-page synthesis over minor side remarks).
- Provide a clear 1-2 sentence "summary" ({'Taiwan Traditional Chinese' if is_chinese else lang_name}) and "summary_tw" (Taiwan Traditional Chinese).
- Provide 2 concise "subtopics" for the bilingual mind map, each with "label_tw", "label_original", and one "evidence_index" from the pool.
- Also provide "paper_title_tw" (Taiwan Traditional Chinese translation of the paper title, if known).

Return JSON:
{{
  "paper_title_tw": "論文繁體中文標題",
  "sections": {{
    "research_background": {{
      "evidence_indices": [0],
      "summary": "...",
      "summary_tw": "...",
      "subtopics": [
        {{"label_tw": "子主題", "label_original": "Subtopic", "evidence_index": 0}}
      ]
    }},
    "research_objectives": {{ ... }},
    "methodology": {{ ... }},
    "research_findings": {{ ... }},
    "core_arguments": {{ ... }},
    "conclusion": {{ ... }}
  }}
}}
"""
        synthesized: dict[str, Any] = {}
        try:
            parsed = self._parse_json(
                self._chat(system, user, num_predict=2400, num_ctx=8192)
            )
            synthesized = parsed if isinstance(parsed, dict) else {}
        except Exception as exc:
            logger.warning("Section synthesis failed, falling back to direct verified items: %s", exc)

        return {
            "pool": pool,
            "synthesized": synthesized,
            "section_order": section_order,
        }

    def analyze_literature(
        self,
        request: AnalysisRequest,
        document: DocumentExtractionData,
    ) -> dict[str, Any]:
        """Extract evidence first, then synthesize a grounded report and hierarchy."""
        if document.document_id != request.document_id:
            raise OllamaServiceError("請求與 PDF 的 document_id 不一致。")

        primary_language, detected_title = _infer_primary_language(document)
        is_foreign = primary_language not in {LanguageCode.ZH_CN, LanguageCode.ZH_TW}
        is_zh_tw = primary_language == LanguageCode.ZH_TW

        chunks = ChunkingService.chunk_document(
            document,
            chunk_size=self.chunk_size,
        )
        if not chunks:
            raise OllamaServiceError("PDF 沒有可供分析的文字。")

        general_mode = request.analysis_mode.value == "general"
        glossary = self._build_dynamic_glossary(chunks) if general_mode else []
        verified_items: list[dict[str, Any]] = []

        for index, chunk in enumerate(chunks, start=1):
            analysis_service.set_progress(
                document.document_id,
                "extracting",
                f"正在分析第 {index} / {len(chunks)} 段原文並驗證引句與頁碼…",
                current=index,
                total=len(chunks),
            )
            verified_items.extend(
                self._extract_chunk(
                    chunk,
                    index,
                    len(chunks),
                    primary_language=primary_language,
                    general_mode=general_mode,
                    glossary=glossary,
                )
            )

        required_kinds = {
            "background", "objective", "method",
            "argument", "finding", "conclusion",
        }
        first_pass_kinds = {
            str(item.get("kind", "")).strip().lower()
            for item in verified_items
            if item.get("quote")
            and item.get("page_number")
            and item.get("summary")
            and item.get("summary_tw")
        }
        missing_kinds = required_kinds - first_pass_kinds

        if missing_kinds:
            chunk_count = len(chunks)
            selected_indices: set[int] = set()

            def add_candidate_window(start_ratio: float, end_ratio: float) -> None:
                start = int(chunk_count * start_ratio)
                end = min(
                    chunk_count,
                    max(start + 1, int(chunk_count * end_ratio + 0.999)),
                )
                selected_indices.update(range(start, end))

            if {"background", "objective"} & missing_kinds:
                add_candidate_window(0.0, 0.45)
            if "method" in missing_kinds:
                add_candidate_window(0.0, 0.75)
            if {"argument", "finding"} & missing_kinds:
                add_candidate_window(0.2, 0.9)
            if "conclusion" in missing_kinds:
                add_candidate_window(0.55, 1.0)

            ordered_indices = sorted(selected_indices)
            for pos, index in enumerate(ordered_indices, start=1):
                analysis_service.set_progress(
                    document.document_id,
                    "supplemental",
                    f"正在補充檢索 {', '.join(sorted(missing_kinds))} 證據（{pos} / {len(ordered_indices)}）…",
                    current=pos,
                    total=len(ordered_indices),
                )
                supplemental_items = self._extract_chunk(
                    chunks[index],
                    index + 1,
                    chunk_count,
                    primary_language=primary_language,
                    target_kinds=missing_kinds,
                    general_mode=general_mode,
                    glossary=glossary,
                )
                verified_items.extend(supplemental_items)

        if general_mode and not any(
            item.get("kind") == "conclusion"
            and item.get("quote")
            and item.get("page_number")
            and item.get("summary")
            and item.get("summary_tw")
            for item in verified_items
        ):
            verified_items.extend(
                self._recover_terminal_conclusion(
                    document,
                    chunks,
                    primary_language,
                    glossary,
                )
            )

        if len(verified_items) < 5:
            raise OllamaServiceError(
                "成功核對的原文證據不足，無法可靠產生完整報告。"
            )

        usable_items = [
            item for item in verified_items
            if item.get("quote")
            and item.get("page_number")
            and item.get("summary")
            and item.get("summary_tw")
        ]

        if len(usable_items) < 5:
            raise OllamaServiceError(
                "可用的雙語摘要及原文證據不足，無法產生可靠報告。"
            )

        kind_map = {
            "background": "research_background",
            "objective": "research_objectives",
            "method": "methodology",
            "argument": "core_arguments",
            "finding": "research_findings",
            "conclusion": "conclusion",
        }

        grouped: dict[str, list[dict[str, Any]]] = {
            name: [] for name in kind_map.values()
        }
        limitations: list[dict[str, Any]] = []

        for item in usable_items:
            kind = item.get("kind", "").strip().lower()
            target = kind_map.get(kind)
            if target:
                grouped[target].append(item)
            elif kind == "limitation":
                limitations.append(item)

        missing = [name for name, items in grouped.items() if not items]
        if missing:
            raise OllamaServiceError(
                "PDF 原文目前缺少足以支持以下必要分析分類的證據："
                + "、".join(missing)
                + "。系統不會捏造內容補足，請檢查文章內容或重試。"
            )

        def make_statement(
            items_for_stmt: list[dict[str, Any]],
            statement_id: str,
            summary_tw: Optional[str] = None,
            summary_original: Optional[str] = None,
        ) -> dict[str, Any]:
            primary = items_for_stmt[0]
            seen_ev: set[tuple[int, str]] = set()
            evidences = []
            for ev_item in items_for_stmt:
                key = (ev_item["page_number"], ev_item["quote"])
                if key in seen_ev:
                    continue
                seen_ev.add(key)
                evidences.append({
                    "page_number": ev_item["page_number"],
                    "original_quote": ev_item["quote"],
                })
            return {
                "statement_id": statement_id,
                "summary_tw": (summary_tw or primary["summary_tw"]).strip(),
                "summary_original": (
                    (summary_original or primary["summary"]).strip()
                    if is_foreign
                    else None
                ),
                "status": "supported",
                "source": "pdf_recognition",
                "evidence": evidences,
            }

        synthesis_grouped = grouped
        if general_mode:
            analysis_service.set_progress(
                document.document_id,
                "reducing",
                "正在分層整理已核對的原文證據…",
            )
            synthesis_grouped = self._reduce_general_evidence(grouped)

        analysis_service.set_progress(
            document.document_id,
            "outline",
            "正在整理文章章節大綱與實體頁碼範圍…",
        )
        outline = self._build_outline(
            document,
            primary_language,
            usable_items[0],
            verified_items=usable_items,
            general_mode=general_mode,
            glossary=glossary,
        )

        analysis_service.set_progress(
            document.document_id,
            "synthesizing",
            "正在統整學術分析構面與雙語心智圖階層…",
        )
        synth_bundle = self._synthesize_sections(
            synthesis_grouped,
            primary_language,
            detected_title,
            general_mode=general_mode,
            glossary=glossary,
        )
        grouped = synthesis_grouped
        pool: list[dict[str, Any]] = synth_bundle["pool"]
        synth_data: dict[str, Any] = synth_bundle["synthesized"]
        synth_sections = synth_data.get("sections", {}) if isinstance(synth_data.get("sections"), dict) else {}

        report: dict[str, Any] = {
            "document_id": document.document_id,
            "total_pages": document.total_pages,
            "metadata": {},
            "mode": request.analysis_mode.value,
            "topic": request.topic,
            "outline": outline,
            "research_background": None,
            "research_objectives": None,
            "methodology": None,
            "research_findings": None,
            "core_arguments": None,
            "key_points": [],
            "research_limitations": {},
            "conclusion": None,
            "topic_relevance": None,
            "mind_map": {},
        }

        category_labels = {
            "research_background": ("研究背景", "Research background"),
            "research_objectives": ("研究目的", "Research objectives"),
            "methodology": ("研究方法", "Methodology"),
            "core_arguments": ("核心論點", "Core arguments"),
            "research_findings": ("研究發現", "Research findings"),
            "conclusion": ("研究結論", "Conclusion"),
        }

        paper_title_tw = str(synth_data.get("paper_title_tw") or "").strip()
        if not paper_title_tw:
            paper_title_tw = detected_title or "論文標題"

        root: dict[str, Any] = {
            "category": "paper_title",
            "label_tw": paper_title_tw if is_foreign else (detected_title or "論文標題"),
            "label_original": (detected_title or "Paper title") if is_foreign else None,
            "source_item_ids": ["metadata.title"],
            "evidence": [],
            "children": [],
        }

        for section_name, _ in synth_bundle["section_order"]:
            fallback_list = grouped[section_name]
            if section_name == "conclusion":
                fallback_list = sorted(fallback_list, key=lambda x: x["page_number"], reverse=True)
            sec_synth = synth_sections.get(section_name, {})
            if not isinstance(sec_synth, dict):
                sec_synth = {}

            chosen_items: list[dict[str, Any]] = []
            raw_indices = sec_synth.get("evidence_indices", [])
            if isinstance(raw_indices, list):
                for idx in raw_indices:
                    if isinstance(idx, int) and 0 <= idx < len(pool):
                        chosen_items.append(pool[idx])
                        if len(chosen_items) >= 3:
                            break
            if not chosen_items:
                chosen_items = fallback_list[:2]

            synth_summary = str(sec_synth.get("summary") or "").strip()
            synth_summary_tw = str(sec_synth.get("summary_tw") or "").strip()
            if primary_language == LanguageCode.EN and synth_summary:
                if _contains_cjk(synth_summary) or _NON_ENGLISH_LEAK_RE.search(synth_summary):
                    synth_summary = ""

            stmt = make_statement(
                chosen_items,
                section_name,
                summary_tw=synth_summary_tw or None,
                summary_original=synth_summary or None,
            )
            report[section_name] = stmt

            label_tw, label_original = category_labels[section_name]
            subnodes: list[dict[str, Any]] = []
            raw_subtopics = sec_synth.get("subtopics", [])
            if isinstance(raw_subtopics, list):
                for sub in raw_subtopics[:3]:
                    if not isinstance(sub, dict):
                        continue
                    sub_tw = str(sub.get("label_tw") or "").strip()
                    sub_orig = str(sub.get("label_original") or "").strip()
                    sub_idx = sub.get("evidence_index")
                    ev_item = (
                        pool[sub_idx]
                        if isinstance(sub_idx, int) and 0 <= sub_idx < len(pool)
                        else chosen_items[0]
                    )
                    if not sub_tw:
                        continue
                    if is_foreign and not sub_orig:
                        sub_orig = ev_item["summary"]
                    subnodes.append({
                        "category": section_name,
                        "label_tw": sub_tw,
                        "label_original": sub_orig if is_foreign else None,
                        "source_item_ids": [section_name],
                        "evidence": [{
                            "page_number": ev_item["page_number"],
                            "original_quote": ev_item["quote"],
                        }],
                        "children": [],
                    })

            if not subnodes:
                for ev_item in chosen_items[:2]:
                    subnodes.append({
                        "category": section_name,
                        "label_tw": ev_item["summary_tw"],
                        "label_original": ev_item["summary"] if is_foreign else None,
                        "source_item_ids": [section_name],
                        "evidence": [{
                            "page_number": ev_item["page_number"],
                            "original_quote": ev_item["quote"],
                        }],
                        "children": [],
                    })

            root["children"].append({
                "category": section_name,
                "label_tw": (
                    label_tw if general_mode else f"{label_tw}：{stmt['summary_tw']}"
                ),
                "label_original": (
                    label_original
                    if general_mode and is_foreign
                    else (
                        f"{label_original}: {stmt['summary_original']}"
                        if is_foreign and stmt["summary_original"]
                        else None
                    )
                ),
                "source_item_ids": [section_name],
                "evidence": stmt["evidence"],
                "children": subnodes,
            })

        # Build 5–10 key points from distinct, verified source records.
        selected_key_items: list[dict[str, Any]] = []
        seen_quotes_kp: set[str] = set()

        preferred = (
            grouped["research_findings"]
            + grouped["core_arguments"]
            + grouped["research_objectives"]
            + grouped["methodology"]
            + grouped["conclusion"]
            + grouped["research_background"]
        )

        for item in preferred + usable_items:
            quote = item["quote"]
            if quote in seen_quotes_kp:
                continue
            seen_quotes_kp.add(quote)
            selected_key_items.append(item)
            if len(selected_key_items) >= 8:
                break

        if len(selected_key_items) < 5:
            raise OllamaServiceError(
                "文章中可獨立核對的重點不足 5 項，無法符合報告 Schema。"
            )

        for index, item in enumerate(selected_key_items, start=1):
            report["key_points"].append({
                "finding_id": f"key_point_{index}",
                "topic": item["summary_tw"] if is_zh_tw else item["summary"],
                "topic_tw": None if is_zh_tw else item["summary_tw"],
                "statement": make_statement(
                    [item],
                    f"key_point_statement_{index}",
                ),
            })

        if limitations:
            report["research_limitations"] = {
                "status": "present",
                "items": [
                    {
                        "statement": make_statement(
                            [item],
                            f"limitation_{index}",
                        ),
                        "explicitly_stated_by_author": True,
                    }
                    for index, item in enumerate(limitations[:5], start=1)
                ],
                "summary_tw": None,
            }
        else:
            report["research_limitations"] = {
                "status": "not_mentioned",
                "items": [],
                "summary_tw": "【原文未提及】",
            }

        report["mind_map"] = {"root": root}

        if request.topic:
            analysis_service.set_progress(
                document.document_id,
                "topic",
                "正在比對文獻內容與研究主題之實質關聯性…",
            )
            relevance_items = usable_items[:15]
            compact_records = [
                {
                    "index": index,
                    "kind": item["kind"],
                    "page": item["page_number"],
                    "summary": item["summary"],
                    "summary_tw": item["summary_tw"],
                }
                for index, item in enumerate(relevance_items)
            ]

            relevance_system = (
                "You are an academic relevance evaluator. "
                "Use only the supplied PDF-derived summaries. "
                "Do not rely on superficial keyword matching; evaluate substantive alignment "
                "with research objectives, methods, findings, and conclusions. "
                "Do not use outside knowledge. Return valid JSON only."
            )

            relevance_user = f"""
Evaluate how relevant this article is to the user's topic.

Topic: {request.topic}

Evidence records:
{json.dumps(compact_records, ensure_ascii=False)}

Return JSON:
{{
  "level": "highly_relevant or partially_relevant or low_relevance",
  "reasons": [0],
  "related_sections": [0],
  "recommended_reading": [0]
}}

Rules:
- Each array must contain 1 to 3 valid record indices from above.
- Use only indices shown above.
- Return JSON only.
"""

            relevance = self._parse_json(
                self._chat(
                    relevance_system,
                    relevance_user,
                    num_predict=600,
                )
            )

            def relevance_statements(field: str, prefix: str) -> list[dict[str, Any]]:
                indexes = relevance.get(field, [])
                if not isinstance(indexes, list):
                    indexes = []

                result = []
                seen_idx: set[int] = set()
                for index in indexes:
                    if not isinstance(index, int) or index in seen_idx:
                        continue
                    if index < 0 or index >= len(relevance_items):
                        continue
                    seen_idx.add(index)
                    item = relevance_items[index]
                    result.append(
                        make_statement([item], f"{prefix}_{index}")
                    )
                    if len(result) >= 3:
                        break

                if not result:
                    item = relevance_items[0]
                    result.append(
                        make_statement([item], f"{prefix}_fallback")
                    )
                return result

            level = relevance.get("level")
            if level not in (
                "highly_relevant",
                "partially_relevant",
                "low_relevance",
            ):
                level = "partially_relevant"

            report["topic_relevance"] = {
                "level": level,
                "reasons": relevance_statements("reasons", "relevance_reason"),
                "related_sections": relevance_statements(
                    "related_sections",
                    "relevance_section",
                ),
                "recommended_reading": relevance_statements(
                    "recommended_reading",
                    "relevance_reading",
                ),
            }

            level_tw_map = {
                "highly_relevant": "高度相關",
                "partially_relevant": "部分相關",
                "low_relevance": "低度相關",
            }
            level_en_map = {
                "highly_relevant": "Highly relevant",
                "partially_relevant": "Partially relevant",
                "low_relevance": "Low relevance",
            }
            relevance_children = [
                {
                    "category": "topic_relevance",
                    "label_tw": f"評定：{level_tw_map[level]}",
                    "label_original": f"Assessment: {level_en_map[level]}" if is_foreign else None,
                    "source_item_ids": [report["topic_relevance"]["reasons"][0]["statement_id"]],
                    "evidence": report["topic_relevance"]["reasons"][0]["evidence"],
                    "children": [],
                }
            ]
            root["children"].append({
                "category": "topic_relevance",
                "label_tw": f"主題相關性：{request.topic}",
                "label_original": f"Topic relevance: {request.topic}" if is_foreign else None,
                "source_item_ids": [
                    statement["statement_id"]
                    for statement in report["topic_relevance"]["reasons"]
                ],
                "evidence": [],
                "children": relevance_children,
            })

        if general_mode:
            report = self._polish_general_translations(report, glossary)

        return report
