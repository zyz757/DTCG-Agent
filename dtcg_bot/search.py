"""Offline rule search, cross-reference resolver, and Q&A engine for DTCG V2.3."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from .parser import normalize_rule_id

# Common DTCG domain terms to improve Chinese tokenization without external deps
DOMAIN_TERMS = sorted(
    [
        "数码宝贝", "数码蛋", "驯兽师", "选项卡牌", "进化源", "进化源效果",
        "安防卡牌", "安防攻击", "安防效果", "安防数码宝贝", "安防区", "安防",
        "内存值", "内存条", "指示物", "替代卡", "卡组", "数码蛋卡组", "废弃区",
        "养成区", "战斗区", "手牌", "公开信息", "非公开信息",
        "激活状态", "休息状态", "表示形式", "登场", "进化", "退化", "超进化",
        "联展进化", "爆裂进化", "装甲解除", "数码合体", "心灵链接",
        "主要阶段", "抽卡阶段", "激活阶段", "育成阶段", "回合结束时", "回合开始时",
        "攻击宣言", "反击时点", "阻挡时点", "成立的确认", "安防判定", "战斗",
        "诱发型效果", "常在型效果", "启动型效果", "规则处理", "规则判定",
        "关键词效果", "颜色条件", "费用", "代替费用", "消灭", "消去", "返回手牌",
        "返回卡组", "诱发", "发动", "解决", "待解决", "同时诱发", "回合玩家",
        "非回合玩家", "胜利条件", "败北", "认输", "洗牌", "对象",
        "速攻", "阻挡者", "贯通", "复原", "安防攻击", "同行", "突进", "回避",
        "保存", "素材保存", "延迟", "诱饵", "冰装", "超频", "旋风", "碰撞",
        "格斗", "护盾", "干扰", "连携", "突袭", "同归于尽", "装甲",
    ],
    key=len,
    reverse=True,
)

STOP_CHARS = set("的了是在有和与或也就都而及着把被让给向从到对为以于中上下的？?！!。，,、；;：:（）()《》≪≫【】[]“”\"' ")
RULE_ID_QUERY_RE = re.compile(r"^\s*(?:条款|规则|第)?\s*(\d+-\d+(?:[.-]\d+)*)\.?\s*$")
CHAPTER_QUERY_RE = re.compile(r"^\s*(?:第\s*(\d+)\s*章|(\d+)-)\s*$")
EMBEDDED_RULE_ID_RE = re.compile(r"\b(\d+-\d+(?:[.-]\d+)*)\b")
ASCII_TOKEN_RE = re.compile(r"[a-zA-Z0-9_+-]+")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    """Tokenize Chinese + English/number DTCG text using domain terms and bigrams."""
    if not text:
        return []
    lowered = text.lower()
    tokens: list[str] = []

    # 1. Extract ASCII/numeric tokens (e.g. DP, +1000, Lv.3, 10-5)
    for m in ASCII_TOKEN_RE.finditer(lowered):
        tok = m.group(0)
        if len(tok) >= 1:
            tokens.append(tok)

    # 2. Extract domain terms
    for term in DOMAIN_TERMS:
        if term in text:
            count = text.count(term)
            tokens.extend([term] * min(count, 3))

    # 3. Extract CJK bigrams and meaningful unigrams
    for m in CJK_RUN_RE.finditer(text):
        run = m.group(0)
        if len(run) == 1:
            if run not in STOP_CHARS:
                tokens.append(run)
        else:
            for i in range(len(run) - 1):
                bg = run[i : i + 2]
                if not (bg[0] in STOP_CHARS and bg[1] in STOP_CHARS):
                    tokens.append(bg)
            for ch in run:
                if ch not in STOP_CHARS:
                    tokens.append(ch)

    return tokens


class RuleEngine:
    """Offline DTCG V2.3 Rule Search & Q&A Engine."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.meta: dict[str, Any] = data["meta"]
        self.chapters: list[dict[str, Any]] = data["chapters"]
        self.keywords: list[dict[str, Any]] = data["keywords"]
        self.rules: list[dict[str, Any]] = data["rules"]

        self.chapter_map: dict[str, dict[str, Any]] = {c["id"]: c for c in self.chapters}
        self.rule_map: dict[str, dict[str, Any]] = {r["id"]: r for r in self.rules}
        self.children_map: dict[str, list[dict[str, Any]]] = {}
        for r in self.rules:
            pid = r.get("parent_id")
            if pid:
                self.children_map.setdefault(pid, []).append(r)

        self.keyword_map: dict[str, dict[str, Any]] = {
            k["name"]: k for k in self.keywords
        }

        # Build BM25 index
        self._doc_tokens: list[Counter[str]] = []
        self._doc_lens: list[int] = []
        self._df: Counter[str] = Counter()
        self._build_bm25_index()

    def _build_bm25_index(self) -> None:
        total_len = 0
        for r in self.rules:
            parent_text = ""
            pid = r.get("parent_id")
            if pid and pid in self.rule_map:
                parent_text = self.rule_map[pid]["text"][:60]
            combined = f"{r['id']} {r['chapter_title']} {parent_text} {r['text']}"
            toks = tokenize(combined)
            tf = Counter(toks)
            self._doc_tokens.append(tf)
            dlen = len(toks)
            self._doc_lens.append(dlen)
            total_len += dlen
            for t in tf:
                self._df[t] += 1

        self._n_docs = len(self.rules)
        self._avgdl = (total_len / self._n_docs) if self._n_docs else 1.0

    def get_breadcrumb(self, rule_id: str) -> str:
        """Build human-readable hierarchy path for a rule."""
        r = self.rule_map.get(rule_id)
        if not r:
            return ""
        parts = [f"{r['chapter_id']}- {r['chapter_title']}"]
        ancestors: list[str] = []
        pid = r.get("parent_id")
        while pid and pid in self.rule_map:
            pr = self.rule_map[pid]
            snippet = pr["text"][:24] + ("..." if len(pr["text"]) > 24 else "")
            ancestors.append(f"{pr['id']} {snippet}")
            pid = pr.get("parent_id")
        parts.extend(reversed(ancestors))
        return " > ".join(parts)

    def get_subtree(self, rule_id: str, max_items: int = 20) -> list[dict[str, Any]]:
        """Return a rule and its descendant sub-rules in document order."""
        norm = normalize_rule_id(rule_id)
        root = self.rule_map.get(norm)
        if not root:
            return []
        result = [root]
        queue = list(self.children_map.get(norm, []))
        while queue and len(result) < max_items:
            node = queue.pop(0)
            result.append(node)
            children = self.children_map.get(node["id"], [])
            if children:
                queue = list(children) + queue
        return result

    def resolve_references(self, rule: dict[str, Any]) -> list[dict[str, Any]]:
        """Resolve cross-reference IDs mentioned in a rule."""
        resolved: list[dict[str, Any]] = []
        for ref_id in rule.get("references", []):
            if ref_id in self.rule_map:
                target = self.rule_map[ref_id]
                resolved.append(
                    {
                        "id": target["id"],
                        "text": target["text"][:100],
                        "page": target["page"],
                    }
                )
            elif ref_id in self.chapter_map:
                ch = self.chapter_map[ref_id]
                resolved.append(
                    {
                        "id": f"{ch['id']}-",
                        "text": ch["title"],
                        "page": ch["page"],
                    }
                )
        return resolved

    def get_chapter_overview(self, chapter_id: str) -> dict[str, Any] | None:
        ch = self.chapter_map.get(chapter_id)
        if not ch:
            return None
        top_rules = [
            r for r in self.rules
            if r["chapter_id"] == chapter_id and r["parent_id"] == chapter_id
        ]
        return {
            "chapter": ch,
            "top_rules": top_rules,
        }

    def search_bm25(self, query: str, top_k: int = 6) -> list[dict[str, Any]]:
        """Search rules using BM25 + exact substring boost."""
        q_tokens = tokenize(query)
        if not q_tokens:
            return []

        k1 = 1.5
        b = 0.75
        q_clean = query.strip()
        # Extract meaningful Chinese phrases (>=2 chars) for exact phrase boost
        phrases = [m.group(0) for m in CJK_RUN_RE.finditer(q_clean) if len(m.group(0)) >= 2]

        scored: list[tuple[float, int]] = []
        for idx, tf in enumerate(self._doc_tokens):
            score = 0.0
            dlen = self._doc_lens[idx]
            for qt in set(q_tokens):
                f = tf.get(qt, 0)
                if f == 0:
                    continue
                df = self._df[qt]
                idf = math.log((self._n_docs - df + 0.5) / (df + 0.5) + 1.0)
                denom = f + k1 * (1.0 - b + b * dlen / self._avgdl)
                score += idf * (f * (k1 + 1.0)) / denom

            if score <= 0:
                continue

            rule_text = self.rules[idx]["text"]
            if q_clean and len(q_clean) >= 2 and q_clean in rule_text:
                score *= 1.6
            else:
                for ph in phrases:
                    if ph in rule_text:
                        score *= 1.15

            scored.append((score, idx))

        scored.sort(key=lambda x: x[0], reverse=True)
        results: list[dict[str, Any]] = []
        for score, idx in scored[:top_k]:
            r = self.rules[idx]
            results.append(
                {
                    "rule": r,
                    "score": round(score, 3),
                    "breadcrumb": self.get_breadcrumb(r["id"]),
                    "references": self.resolve_references(r),
                }
            )
        return results

    def answer(self, query: str, top_k: int = 5) -> dict[str, Any]:
        """Main Q&A entry point returning structured answer + formatted text."""
        q = query.strip()
        if not q:
            return {
                "mode": "empty",
                "summary": "请输入要查询的规则问题、条款编号（如 `1-3.1`、`10-5`）或关键词效果（如 `速攻`、`贯通`）。",
                "items": [],
                "references": [],
            }

        # 1. Exact rule ID query
        m_rule = RULE_ID_QUERY_RE.match(q)
        if m_rule:
            norm_id = normalize_rule_id(m_rule.group(1))
            subtree = self.get_subtree(norm_id, max_items=25)
            if subtree:
                root = subtree[0]
                refs = self.resolve_references(root)
                return {
                    "mode": "rule_exact",
                    "query": q,
                    "summary": f"精准命中条款 **{root['id']}**（第 {root['page']} 页，{self.get_breadcrumb(root['id'])}），共展示 {len(subtree)} 条相关条款：",
                    "items": [
                        {
                            "id": r["id"],
                            "text": r["text"],
                            "page": r["page"],
                            "breadcrumb": self.get_breadcrumb(r["id"]),
                            "references": self.resolve_references(r),
                        }
                        for r in subtree
                    ],
                    "references": refs,
                }

        # 2. Chapter query
        m_ch = CHAPTER_QUERY_RE.match(q)
        if m_ch:
            ch_id = m_ch.group(1) or m_ch.group(2)
            overview = self.get_chapter_overview(ch_id)
            if overview:
                ch = overview["chapter"]
                top_rules = overview["top_rules"]
                return {
                    "mode": "chapter",
                    "query": q,
                    "summary": f"第 **{ch['id']}** 章：{ch['title']}（第 {ch['page']} 页），包含 {len(top_rules)} 个一级条目：",
                    "items": [
                        {
                            "id": r["id"],
                            "text": r["text"],
                            "page": r["page"],
                            "breadcrumb": f"{ch['id']}- {ch['title']}",
                            "references": self.resolve_references(r),
                        }
                        for r in top_rules
                    ],
                    "references": [],
                }

        # 3. Keyword effect direct match (e.g. "速攻", "《贯通》是什么", "冰装怎么结算")
        cleaned_kw = re.sub(r"[《》≪≫？?！!。，, ]", "", q)
        for kw_name, kw_info in self.keyword_map.items():
            if cleaned_kw == kw_name or (
                len(kw_name) >= 2
                and kw_name in cleaned_kw
                and len(cleaned_kw) <= len(kw_name) + 6
            ):
                subtree = self.get_subtree(kw_info["rule_id"], max_items=20)
                refs: list[dict[str, Any]] = []
                seen: set[str] = set()
                for r in subtree:
                    for ref in self.resolve_references(r):
                        if ref["id"] not in seen:
                            seen.add(ref["id"])
                            refs.append(ref)
                return {
                    "mode": "keyword",
                    "query": q,
                    "summary": f"命中关键词效果 **《{kw_name}》**（条款 {kw_info['rule_id']}，第 {kw_info['page']} 页）：",
                    "items": [
                        {
                            "id": r["id"],
                            "text": r["text"],
                            "page": r["page"],
                            "breadcrumb": self.get_breadcrumb(r["id"]),
                            "references": self.resolve_references(r),
                        }
                        for r in subtree
                    ],
                    "references": refs,
                }

        # 4. Natural language BM25 search (+ embedded rule ID boost)
        hits = self.search_bm25(q, top_k=top_k)

        # Also check if user embedded a rule ID inside a longer question
        embedded_items: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        for m in EMBEDDED_RULE_ID_RE.finditer(q):
            norm_id = normalize_rule_id(m.group(1))
            if norm_id in self.rule_map and norm_id not in seen_ids:
                r = self.rule_map[norm_id]
                seen_ids.add(norm_id)
                embedded_items.append(
                    {
                        "id": r["id"],
                        "text": r["text"],
                        "page": r["page"],
                        "breadcrumb": self.get_breadcrumb(r["id"]),
                        "references": self.resolve_references(r),
                        "score": 999.0,
                    }
                )

        items = embedded_items + [
            {
                "id": h["rule"]["id"],
                "text": h["rule"]["text"],
                "page": h["rule"]["page"],
                "breadcrumb": h["breadcrumb"],
                "references": h["references"],
                "score": h["score"],
            }
            for h in hits
            if h["rule"]["id"] not in seen_ids
        ]

        if not items:
            return {
                "mode": "no_match",
                "query": q,
                "summary": f"未在《数码宝贝卡牌对战综合规则 V2.3》中检索到与「{q}」直接相关的条款。建议尝试更精简的关键词（如 `进化源`、`安防判定`、`同时诱发`）或直接输入条款编号。",
                "items": [],
                "references": [],
            }

        all_refs: list[dict[str, Any]] = []
        seen_refs: set[str] = set()
        for it in items:
            for ref in it["references"]:
                if ref["id"] not in seen_refs:
                    seen_refs.add(ref["id"])
                    all_refs.append(ref)

        return {
            "mode": "search",
            "query": q,
            "summary": f"根据《综合规则 V2.3》，为你检索到 **{len(items)}** 条最相关的规则依据：",
            "items": items[:top_k],
            "references": all_refs[:8],
        }


def format_answer_text(resp: dict[str, Any]) -> str:
    """Format structured answer dict into clean terminal text."""
    lines: list[str] = []
    lines.append(resp["summary"].replace("**", ""))
    items = resp.get("items", [])
    if items:
        lines.append("")
        for it in items:
            lines.append(f"[{it['id']}] (P.{it['page']}) {it['text']}")
            if it.get("breadcrumb"):
                lines.append(f"    路径: {it['breadcrumb']}")
    refs = resp.get("references", [])
    if refs:
        lines.append("")
        lines.append("关联条款（可直接输入编号查看）：")
        for ref in refs:
            lines.append(f"  - {ref['id']} (P.{ref['page']}): {ref['text']}")
    return "\n".join(lines)
