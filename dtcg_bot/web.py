"""Local Web Chat Server for the DTCG V2.3 Offline Rule Bot (stdlib http.server)."""

from __future__ import annotations

import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .parser import load_or_build_rules
from .search import RuleEngine

HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DTCG 综合规则 V2.3 离线规则机器人</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: #1e293b;
      --panel-2: #273449;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-hover: #0ea5e9;
      --border: #334155;
      --chip: #0f2942;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
      background: var(--bg);
      color: var(--text);
      height: 100vh;
      display: flex;
      flex-direction: column;
    }
    header {
      padding: 14px 20px;
      background: var(--panel);
      border-bottom: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    header h1 {
      margin: 0;
      font-size: 18px;
      font-weight: 600;
    }
    header .meta {
      font-size: 12px;
      color: var(--muted);
    }
    .layout {
      flex: 1;
      display: flex;
      min-height: 0;
    }
    aside {
      width: 280px;
      background: var(--panel);
      border-right: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      min-height: 0;
    }
    .tabs {
      display: flex;
      border-bottom: 1px solid var(--border);
    }
    .tabs button {
      flex: 1;
      padding: 10px;
      background: transparent;
      border: none;
      color: var(--muted);
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
    }
    .tabs button.active {
      color: var(--accent);
      border-bottom: 2px solid var(--accent);
    }
    .sidebar-list {
      flex: 1;
      overflow-y: auto;
      padding: 8px;
    }
    .side-item {
      display: block;
      width: 100%;
      text-align: left;
      padding: 8px 10px;
      margin-bottom: 4px;
      background: transparent;
      border: 1px solid transparent;
      border-radius: 6px;
      color: var(--text);
      cursor: pointer;
      font-size: 13px;
    }
    .side-item:hover {
      background: var(--panel-2);
      border-color: var(--border);
    }
    .side-item .sub {
      color: var(--muted);
      font-size: 11px;
      margin-left: 6px;
    }
    main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    #chat {
      flex: 1;
      overflow-y: auto;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .msg {
      max-width: 860px;
      padding: 12px 16px;
      border-radius: 10px;
      line-height: 1.6;
      font-size: 14px;
    }
    .msg.user {
      align-self: flex-end;
      background: #0369a1;
      color: #fff;
    }
    .msg.bot {
      align-self: flex-start;
      background: var(--panel);
      border: 1px solid var(--border);
      width: 100%;
    }
    .summary {
      margin-bottom: 10px;
      font-weight: 500;
    }
    .rule-card {
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
      margin-bottom: 8px;
    }
    .rule-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 4px;
      gap: 8px;
    }
    .rule-id {
      color: var(--accent);
      font-weight: 600;
      cursor: pointer;
      text-decoration: underline;
    }
    .rule-page {
      font-size: 12px;
      color: var(--muted);
    }
    .rule-breadcrumb {
      font-size: 11px;
      color: var(--muted);
      margin-top: 4px;
    }
    .refs {
      margin-top: 10px;
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .ref-chip {
      background: var(--chip);
      border: 1px solid #0ea5e955;
      color: var(--accent);
      border-radius: 999px;
      padding: 3px 10px;
      font-size: 12px;
      cursor: pointer;
    }
    .ref-chip:hover {
      background: #0ea5e922;
    }
    .composer {
      padding: 14px 20px;
      background: var(--panel);
      border-top: 1px solid var(--border);
      display: flex;
      gap: 10px;
    }
    .composer input {
      flex: 1;
      padding: 10px 14px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--bg);
      color: var(--text);
      font-size: 14px;
      outline: none;
    }
    .composer input:focus {
      border-color: var(--accent);
    }
    .composer button {
      padding: 10px 20px;
      border-radius: 8px;
      border: none;
      background: var(--accent);
      color: #082f49;
      font-weight: 600;
      cursor: pointer;
      font-size: 14px;
    }
    .composer button:hover {
      background: var(--accent-hover);
      color: #fff;
    }
    @media (max-width: 768px) {
      aside { display: none; }
    }
  </style>
</head>
<body>
  <header>
    <h1>DTCG 综合规则 V2.3 · 离线规则处理机器人</h1>
    <div class="meta" id="meta">正在加载规则库...</div>
  </header>
  <div class="layout">
    <aside>
      <div class="tabs">
        <button id="tab-chapters" class="active" onclick="switchTab('chapters')">章节目录</button>
        <button id="tab-keywords" onclick="switchTab('keywords')">关键词效果</button>
      </div>
      <div class="sidebar-list" id="sidebar-list"></div>
    </aside>
    <main>
      <div id="chat"></div>
      <form class="composer" onsubmit="handleSubmit(event)">
        <input id="query" type="text" placeholder="输入规则问题、条款编号（如 1-3.1、10-5）或关键词效果（如 速攻、冰装）..." autocomplete="off" />
        <button type="submit">查询</button>
      </form>
    </main>
  </div>

  <script>
    let META = null;
    let CURRENT_TAB = 'chapters';

    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    async function init() {
      const res = await fetch('/api/meta');
      META = await res.json();
      document.getElementById('meta').textContent =
        `${META.meta.total_chapters} 章 · ${META.meta.total_rules} 条规则 · ${META.meta.total_keywords} 个关键词效果 · 纯本地离线`;
      renderSidebar();
      appendBotWelcome();
    }

    function switchTab(tab) {
      CURRENT_TAB = tab;
      document.getElementById('tab-chapters').classList.toggle('active', tab === 'chapters');
      document.getElementById('tab-keywords').classList.toggle('active', tab === 'keywords');
      renderSidebar();
    }

    function renderSidebar() {
      const list = document.getElementById('sidebar-list');
      list.innerHTML = '';
      if (!META) return;
      if (CURRENT_TAB === 'chapters') {
        for (const ch of META.chapters) {
          const btn = document.createElement('button');
          btn.className = 'side-item';
          btn.innerHTML = `${escapeHtml(ch.id)}- ${escapeHtml(ch.title)}<span class="sub">P.${ch.page}</span>`;
          btn.onclick = () => sendQuery(`${ch.id}-`);
          list.appendChild(btn);
        }
      } else {
        for (const kw of META.keywords) {
          const btn = document.createElement('button');
          btn.className = 'side-item';
          btn.innerHTML = `《${escapeHtml(kw.name)}》<span class="sub">${escapeHtml(kw.rule_id)}</span>`;
          btn.onclick = () => sendQuery(kw.name);
          list.appendChild(btn);
        }
      }
    }

    function appendBotWelcome() {
      const chat = document.getElementById('chat');
      const div = document.createElement('div');
      div.className = 'msg bot';
      div.innerHTML = `
        <div class="summary">你好！我是《数码宝贝卡牌对战综合规则 V2.3》离线规则处理机器人。</div>
        <div>你可以直接提问，或者试试以下示例：</div>
        <div class="refs">
          <button class="ref-chip" onclick="sendQuery('1-3.1')">1-3.1 文本优先原则</button>
          <button class="ref-chip" onclick="sendQuery('速攻')">《速攻》</button>
          <button class="ref-chip" onclick="sendQuery('冰装')">《冰装》</button>
          <button class="ref-chip" onclick="sendQuery('同时诱发怎么处理')">同时诱发怎么处理</button>
          <button class="ref-chip" onclick="sendQuery('颜色条件怎么满足')">颜色条件怎么满足</button>
        </div>
      `;
      chat.appendChild(div);
    }

    function handleSubmit(e) {
      e.preventDefault();
      const input = document.getElementById('query');
      const q = input.value.trim();
      if (!q) return;
      input.value = '';
      sendQuery(q);
    }

    async function sendQuery(q) {
      const chat = document.getElementById('chat');
      const u = document.createElement('div');
      u.className = 'msg user';
      u.textContent = q;
      chat.appendChild(u);
      chat.scrollTop = chat.scrollHeight;

      const res = await fetch('/api/ask?q=' + encodeURIComponent(q));
      const data = await res.json();

      const b = document.createElement('div');
      b.className = 'msg bot';
      let html = `<div class="summary">${escapeHtml(data.summary).replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>')}</div>`;
      if (data.items && data.items.length) {
        for (const it of data.items) {
          html += `
            <div class="rule-card">
              <div class="rule-head">
                <span class="rule-id" onclick="sendQuery('${escapeHtml(it.id)}')">${escapeHtml(it.id)}</span>
                <span class="rule-page">第 ${it.page} 页</span>
              </div>
              <div>${escapeHtml(it.text)}</div>
              ${it.breadcrumb ? `<div class="rule-breadcrumb">${escapeHtml(it.breadcrumb)}</div>` : ''}
            </div>
          `;
        }
      }
      if (data.references && data.references.length) {
        html += `<div class="refs"><span style="font-size:12px;color:var(--muted)">关联条款：</span>`;
        for (const ref of data.references) {
          html += `<button class="ref-chip" onclick="sendQuery('${escapeHtml(ref.id)}')">${escapeHtml(ref.id)} (P.${ref.page})</button>`;
        }
        html += `</div>`;
      }
      b.innerHTML = html;
      chat.appendChild(b);
      chat.scrollTop = chat.scrollHeight;
    }

    init();
  </script>
</body>
</html>
"""


def make_handler(engine: RuleEngine) -> type[BaseHTTPRequestHandler]:
    class RuleBotHandler(BaseHTTPRequestHandler):
        def _send_json(self, payload: dict[str, Any], status: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path in {"/", "/index.html"}:
                self._send_html(HTML_PAGE)
                return

            if parsed.path == "/api/meta":
                self._send_json(
                    {
                        "meta": engine.meta,
                        "chapters": engine.chapters,
                        "keywords": engine.keywords,
                    }
                )
                return

            if parsed.path == "/api/ask":
                qs = urllib.parse.parse_qs(parsed.query)
                q = qs.get("q", [""])[0]
                top_k = int(qs.get("top_k", ["6"])[0])
                self._send_json(engine.answer(q, top_k=max(1, min(top_k, 20))))
                return

            self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    return RuleBotHandler


def run_web(host: str = "127.0.0.1", port: int = 8000, base_dir: str | None = None) -> None:
    data = load_or_build_rules(base_dir=base_dir)
    engine = RuleEngine(data)
    server = ThreadingHTTPServer((host, port), make_handler(engine))
    print(f"DTCG 离线规则机器人 Web 服务已启动: http://{host}:{port}")
    print("按 Ctrl+C 停止服务。")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nWeb 服务已停止。")
    finally:
        server.server_close()
