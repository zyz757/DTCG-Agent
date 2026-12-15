"""Parse Digimon Card Game Comprehensive Rules V2.3 PDF into structured JSON."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pymupdf

DEFAULT_PDF_NAME = "数码宝贝卡牌对战综合规则V2.3.pdf"
DEFAULT_JSON_REL = Path("data") / "rules_v2_3.json"

CHAPTER_RE = re.compile(r"^(\d+)-\s+(.+)$")
RULE_RE = re.compile(r"^(\d+-\d+(?:[.-]\d+)*)\.\s*(.*)$")
REF_RE = re.compile(r"(?:详见|参照|参考)\s*(\d+(?:[.-]\d+)*)")
TOC_DOTS_RE = re.compile(r"\.{4,}\s*\d+\s*$")
CHANGELOG_START_RE = re.compile(r"^(?:更新履历|改订履历|更新日志|修订记录|\(\d{4}/\d{2}/\d{2}\)\s*Ver\.)")


def normalize_rule_id(rule_id: str) -> str:
    """Normalize rule IDs like '14-8-2' or '14-8.2.' to canonical '14-8.2'."""
    cleaned = rule_id.strip().rstrip(".")
    parts = re.split(r"[.-]", cleaned)
    if len(parts) <= 1:
        return cleaned
    return f"{parts[0]}-{'.'.join(parts[1:])}"


def parent_rule_id(rule_id: str) -> str | None:
    """Return immediate parent ID (e.g. '1-2.3.1' -> '1-2.3', '1-2' -> '1')."""
    if "." in rule_id:
        return rule_id.rsplit(".", 1)[0]
    if "-" in rule_id:
        return rule_id.split("-", 1)[0]
    return None


def _clean_joined_text(lines: list[str]) -> str:
    """Join wrapped PDF lines cleanly without breaking Chinese text or English words."""
    if not lines:
        return ""
    result = lines[0].strip()
    for line in lines[1:]:
        part = line.strip()
        if not part:
            continue
        if result and part:
            # Add space only if ASCII alphanumeric meets ASCII alphanumeric
            if result[-1].isascii() and result[-1].isalnum() and part[0].isascii() and part[0].isalnum():
                result += " " + part
            else:
                result += part
        else:
            result += part
    return re.sub(r"[ \t]{2,}", " ", result).strip()


def parse_pdf(pdf_path: str | Path) -> dict[str, Any]:
    """Parse the DTCG V2.3 PDF into chapters, rules, keywords, and cross-references."""
    pdf_path = Path(pdf_path)
    doc = pymupdf.open(str(pdf_path))

    chapters: list[dict[str, Any]] = []
    rules: list[dict[str, Any]] = []
    changelog_lines: list[str] = []

    in_body = False
    in_changelog = False
    current_chapter: dict[str, Any] | None = None
    current_rule: dict[str, Any] | None = None
    current_rule_lines: list[str] = []

    def flush_rule() -> None:
        nonlocal current_rule, current_rule_lines
        if current_rule is not None:
            text = _clean_joined_text(current_rule_lines)
            current_rule["text"] = text
            refs = []
            seen_refs: set[str] = set()
            for m in REF_RE.finditer(text):
                norm = normalize_rule_id(m.group(1))
                if norm not in seen_refs:
                    seen_refs.add(norm)
                    refs.append(norm)
            current_rule["references"] = refs
            rules.append(current_rule)
        current_rule = None
        current_rule_lines = []

    for page_idx, page in enumerate(doc):
        page_num = page_idx + 1
        raw_text = page.get_text("text")
        lines = [ln.strip() for ln in raw_text.splitlines()]

        for line_idx, line in enumerate(lines):
            if not line:
                continue
            # Skip standalone page number at top/bottom of page
            if line.isdigit() and int(line) == page_num and (line_idx <= 1 or line_idx >= len(lines) - 2):
                continue

            # Skip table of contents lines
            if TOC_DOTS_RE.search(line):
                continue

            # Detect start of body (first real chapter heading after TOC)
            if not in_body:
                m_ch = CHAPTER_RE.match(line)
                if m_ch and m_ch.group(1) == "1":
                    in_body = True
                else:
                    continue

            # Detect start of changelog near the end of the PDF
            if not in_changelog and page_num >= 58 and CHANGELOG_START_RE.match(line):
                flush_rule()
                in_changelog = True
                changelog_lines.append(line)
                continue

            if in_changelog:
                changelog_lines.append(line)
                continue

            # Check chapter heading
            m_ch = CHAPTER_RE.match(line)
            if m_ch:
                flush_rule()
                ch_id = m_ch.group(1)
                ch_title = m_ch.group(2).strip()
                current_chapter = {
                    "id": ch_id,
                    "title": ch_title,
                    "page": page_num,
                }
                chapters.append(current_chapter)
                continue

            # Check rule heading
            m_rule = RULE_RE.match(line)
            if m_rule:
                flush_rule()
                rule_id = normalize_rule_id(m_rule.group(1))
                rest = m_rule.group(2).strip()
                ch_id = current_chapter["id"] if current_chapter else rule_id.split("-", 1)[0]
                ch_title = current_chapter["title"] if current_chapter else ""
                current_rule = {
                    "id": rule_id,
                    "chapter_id": ch_id,
                    "chapter_title": ch_title,
                    "parent_id": parent_rule_id(rule_id),
                    "page": page_num,
                    "text": "",
                    "references": [],
                }
                current_rule_lines = [rest] if rest else []
                continue

            # Continuation line for current rule
            if current_rule is not None:
                current_rule_lines.append(line)

    flush_rule()
    doc.close()

    # Build keyword index from Chapter 15 (关键词效果)
    keywords: list[dict[str, Any]] = []
    kw_re = re.compile(r"^[《≪](.+?)[》≫]$")
    for r in rules:
        if r["chapter_id"] == "15" and r["parent_id"] == "15":
            m_kw = kw_re.match(r["text"].strip())
            if m_kw:
                keywords.append(
                    {
                        "name": m_kw.group(1),
                        "rule_id": r["id"],
                        "page": r["page"],
                    }
                )

    return {
        "meta": {
            "title": "DIGIMON CARD GAME 综合规则 Ver.2.3",
            "version": "2.3",
            "updated": "2024/08/01",
            "source_pdf": pdf_path.name,
            "total_chapters": len(chapters),
            "total_rules": len(rules),
            "total_keywords": len(keywords),
        },
        "chapters": chapters,
        "keywords": keywords,
        "rules": rules,
        "changelog_preview": changelog_lines[:30],
    }


def save_parsed_rules(pdf_path: str | Path, output_path: str | Path) -> dict[str, Any]:
    """Parse PDF and write structured JSON to disk."""
    data = parse_pdf(pdf_path)
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def load_or_build_rules(
    base_dir: str | Path | None = None,
    force_rebuild: bool = False,
) -> dict[str, Any]:
    """Load cached JSON rules or parse the PDF if cache does not exist."""
    root = Path(base_dir) if base_dir else Path(__file__).resolve().parent.parent
    pdf_path = root / DEFAULT_PDF_NAME
    json_path = root / DEFAULT_JSON_REL

    if not force_rebuild and json_path.exists():
        return json.loads(json_path.read_text(encoding="utf-8"))

    if not pdf_path.exists():
        raise FileNotFoundError(f"找不到规则 PDF 文件: {pdf_path}")

    return save_parsed_rules(pdf_path, json_path)
