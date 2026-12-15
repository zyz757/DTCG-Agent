"""Interactive CLI for the DTCG V2.3 Offline Rule Bot."""

from __future__ import annotations

from .parser import load_or_build_rules
from .search import RuleEngine, format_answer_text

HELP_TEXT = """可用命令：
  <任意问题>       自然语言搜索规则（如：安防为0时怎么获胜 / 同时诱发怎么处理）
  <条款编号>       精准查询条款及其子条款（如：1-3.1 / 10-5 / 15-34）
  <关键词效果>     直达第15章关键词效果（如：速攻 / 贯通 / 超频 / 冰装）
  /chapters        列出全部 17 个章节目录
  /chapter <章号>  查看指定章节的一级条目（如：/chapter 15）
  /keywords        列出全部关键词效果
  /help            显示帮助
  /quit            退出程序
"""


def run_cli(base_dir: str | None = None) -> None:
    data = load_or_build_rules(base_dir=base_dir)
    engine = RuleEngine(data)
    meta = engine.meta

    print("=" * 60)
    print(f"  {meta['title']} - 离线规则处理机器人 (CLI)")
    print(f"  已加载 {meta['total_chapters']} 章 / {meta['total_rules']} 条规则 / {meta['total_keywords']} 个关键词效果")
    print("  输入 /help 查看命令，输入 /quit 退出")
    print("=" * 60)

    while True:
        try:
            raw = input("\nDTCG> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break

        if not raw:
            continue

        cmd = raw.lower()
        if cmd in {"/quit", "/exit", "quit", "exit", "q"}:
            print("已退出。")
            break

        if cmd in {"/help", "help", "?"}:
            print(HELP_TEXT)
            continue

        if cmd == "/chapters":
            print("\n综合规则章节目录：")
            for ch in engine.chapters:
                print(f"  {ch['id']:>2}- {ch['title']} (P.{ch['page']})")
            continue

        if cmd.startswith("/chapter "):
            ch_id = raw.split(None, 1)[1].strip()
            resp = engine.answer(f"{ch_id}-")
            print("\n" + format_answer_text(resp))
            continue

        if cmd == "/keywords":
            print(f"\n全部关键词效果（共 {len(engine.keywords)} 个）：")
            for kw in engine.keywords:
                print(f"  《{kw['name']}》 -> {kw['rule_id']} (P.{kw['page']})")
            continue

        resp = engine.answer(raw)
        print("\n" + format_answer_text(resp))
