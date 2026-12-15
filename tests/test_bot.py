"""Unit tests for the DTCG V2.3 Offline Rule Bot."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.parse
import urllib.request
from http.server import ThreadingHTTPServer

from dtcg_bot.parser import load_or_build_rules, normalize_rule_id
from dtcg_bot.search import RuleEngine
from dtcg_bot.web import make_handler


class TestDTCGRuleBot(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_or_build_rules(force_rebuild=True)
        cls.engine = RuleEngine(cls.data)

    def test_parse_completeness(self) -> None:
        meta = self.data["meta"]
        self.assertEqual(meta["total_chapters"], 17)
        self.assertGreater(meta["total_rules"], 500)
        self.assertGreater(meta["total_keywords"], 20)

    def test_normalize_rule_id(self) -> None:
        self.assertEqual(normalize_rule_id("14-8-2"), "14-8.2")
        self.assertEqual(normalize_rule_id("1-3.1."), "1-3.1")
        self.assertEqual(normalize_rule_id("10-5"), "10-5")

    def test_exact_rule_query(self) -> None:
        resp = self.engine.answer("1-3.1")
        self.assertEqual(resp["mode"], "rule_exact")
        self.assertEqual(resp["items"][0]["id"], "1-3.1")
        self.assertIn("文本内容为优先", resp["items"][0]["text"])

    def test_keyword_query(self) -> None:
        resp = self.engine.answer("冰装")
        self.assertEqual(resp["mode"], "keyword")
        self.assertTrue(any("进化源张数" in it["text"] for it in resp["items"]))

    def test_chapter_query(self) -> None:
        resp = self.engine.answer("15-")
        self.assertEqual(resp["mode"], "chapter")
        self.assertGreater(len(resp["items"]), 20)

    def test_bm25_natural_language_search(self) -> None:
        resp = self.engine.answer("颜色条件怎么满足")
        self.assertEqual(resp["mode"], "search")
        self.assertGreater(len(resp["items"]), 0)
        self.assertTrue(any("4-17" in it["id"] for it in resp["items"]))

    def test_web_api_endpoints(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.engine))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta") as r:
                meta_payload = json.loads(r.read().decode("utf-8"))
                self.assertEqual(meta_payload["meta"]["total_chapters"], 17)

            q = urllib.parse.quote("1-3.1")
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ask?q={q}") as r:
                ask_payload = json.loads(r.read().decode("utf-8"))
                self.assertEqual(ask_payload["mode"], "rule_exact")
                self.assertEqual(ask_payload["items"][0]["id"], "1-3.1")

            # Test POST /api/ask with a 1x1 PNG image + text query
            tiny_png_b64 = (
                "data:image/png;base64,"
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
            req_body = json.dumps({"query": "冰装", "image": tiny_png_b64}).encode("utf-8")
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/ask",
                data=req_body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as r:
                post_payload = json.loads(r.read().decode("utf-8"))
                self.assertEqual(post_payload["mode"], "keyword")
                self.assertEqual(post_payload["image_info"]["width"], 1)
                self.assertEqual(post_payload["image_info"]["height"], 1)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
