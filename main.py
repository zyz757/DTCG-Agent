"""Unified CLI / Web / Parser entrypoint for DTCG V2.3 Offline Rule Bot."""

from __future__ import annotations

import argparse

from dtcg_bot.cli import run_cli
from dtcg_bot.parser import load_or_build_rules
from dtcg_bot.search import RuleEngine, format_answer_text
from dtcg_bot.web import run_web


def main() -> None:
    parser = argparse.ArgumentParser(
        description="数码宝贝卡牌对战综合规则 V2.3 离线规则处理机器人"
    )
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("cli", help="启动交互式命令行机器人")

    p_web = sub.add_parser("web", help="启动本地 Web 聊天界面")
    p_web.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    p_web.add_argument("--port", type=int, default=8000, help="监听端口（默认 8000）")

    sub.add_parser("parse", help="重新解析 PDF 并生成 data/rules_v2_3.json")

    p_ask = sub.add_parser("ask", help="单次命令行查询")
    p_ask.add_argument("query", nargs="+", help="规则问题、条款编号或关键词效果")

    args = parser.parse_args()

    if args.command == "parse":
        data = load_or_build_rules(force_rebuild=True)
        meta = data["meta"]
        print(
            f"解析完成：{meta['total_chapters']} 章 / {meta['total_rules']} 条规则 / {meta['total_keywords']} 个关键词效果"
        )
    elif args.command == "web":
        run_web(host=args.host, port=args.port)
    elif args.command == "ask":
        data = load_or_build_rules()
        engine = RuleEngine(data)
        resp = engine.answer(" ".join(args.query))
        print(format_answer_text(resp))
    else:
        run_cli()


if __name__ == "__main__":
    main()
