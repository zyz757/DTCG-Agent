"""Local Web Chat Server for the DTCG V2.3 Offline Rule Bot (stdlib http.server)."""

from __future__ import annotations

import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .image_ocr import inspect_and_ocr_image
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
    .composer-wrap {
      background: var(--panel);
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
    }
    .preview-bar {
      display: none;
      padding: 10px 20px 0 20px;
      align-items: center;
      gap: 10px;
    }
    .preview-bar.show {
      display: flex;
    }
    .preview-thumb {
      position: relative;
      display: inline-flex;
      align-items: center;
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 4px;
    }
    .preview-thumb img {
      max-height: 72px;
      max-width: 140px;
      border-radius: 4px;
      display: block;
    }
    .preview-remove {
      position: absolute;
      top: -8px;
      right: -8px;
      width: 20px;
      height: 20px;
      border-radius: 50%;
      border: none;
      background: #ef4444;
      color: #fff;
      font-size: 12px;
      line-height: 20px;
      text-align: center;
      cursor: pointer;
      padding: 0;
    }
    .preview-name {
      font-size: 12px;
      color: var(--muted);
    }
    .composer {
      padding: 14px 20px;
      display: flex;
      gap: 10px;
      align-items: center;
    }
    .composer.dragover {
      background: #0ea5e918;
      outline: 2px dashed var(--accent);
      outline-offset: -4px;
    }
    .icon-btn {
      padding: 10px 12px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--panel-2);
      color: var(--text);
      cursor: pointer;
      font-size: 14px;
      white-space: nowrap;
    }
    .icon-btn:hover {
      border-color: var(--accent);
      color: var(--accent);
    }
    .msg-img {
      display: block;
      max-width: 280px;
      max-height: 240px;
      border-radius: 8px;
      margin-bottom: 6px;
      cursor: zoom-in;
      border: 1px solid rgba(255, 255, 255, 0.2);
    }
    .ocr-box {
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px 10px;
      margin-bottom: 10px;
      font-size: 12px;
      color: var(--muted);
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
      <div class="composer-wrap">
        <div class="preview-bar" id="preview-bar">
          <div class="preview-thumb">
            <img id="preview-img" src="" alt="待发送图片" />
            <button type="button" class="preview-remove" onclick="clearPendingImage()" title="移除图片">×</button>
          </div>
          <span class="preview-name" id="preview-name"></span>
        </div>
        <form class="composer" id="composer" onsubmit="handleSubmit(event)">
          <input id="image-input" type="file" accept="image/*" style="display:none" onchange="handleFileSelect(event)" />
          <button type="button" class="icon-btn" onclick="document.getElementById('image-input').click()" title="上传图片（也支持直接粘贴截图或拖拽图片）">📷 图片</button>
          <input id="query" type="text" placeholder="输入规则问题、条款编号，或直接 Ctrl+V 粘贴/拖拽卡图截图..." autocomplete="off" />
          <button type="submit">发送</button>
        </form>
      </div>
    </main>
  </div>

  <script>
    let META = null;
    let CURRENT_TAB = 'chapters';
    let PENDING_IMAGE = null;
    let PENDING_FILENAME = '';

    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    function setPendingImage(dataUrl, filename) {
      PENDING_IMAGE = dataUrl;
      PENDING_FILENAME = filename || '粘贴的图片.png';
      document.getElementById('preview-img').src = dataUrl;
      document.getElementById('preview-name').textContent = PENDING_FILENAME;
      document.getElementById('preview-bar').classList.add('show');
    }

    function clearPendingImage() {
      PENDING_IMAGE = null;
      PENDING_FILENAME = '';
      document.getElementById('preview-img').src = '';
      document.getElementById('preview-name').textContent = '';
      document.getElementById('preview-bar').classList.remove('show');
      document.getElementById('image-input').value = '';
    }

    function readImageFile(file) {
      if (!file || !file.type.startsWith('image/')) return;
      const reader = new FileReader();
      reader.onload = () => setPendingImage(reader.result, file.name || '图片.png');
      reader.readAsDataURL(file);
    }

    function handleFileSelect(e) {
      const file = e.target.files && e.target.files[0];
      if (file) readImageFile(file);
    }

    document.addEventListener('paste', (e) => {
      const items = e.clipboardData && e.clipboardData.items;
      if (!items) return;
      for (const item of items) {
        if (item.type && item.type.startsWith('image/')) {
          const file = item.getAsFile();
          if (file) {
            readImageFile(file);
            e.preventDefault();
            break;
          }
        }
      }
    });

    const composerEl = document.getElementById('composer');
    composerEl.addEventListener('dragover', (e) => {
      e.preventDefault();
      composerEl.classList.add('dragover');
    });
    composerEl.addEventListener('dragleave', () => {
      composerEl.classList.remove('dragover');
    });
    composerEl.addEventListener('drop', (e) => {
      e.preventDefault();
      composerEl.classList.remove('dragover');
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      if (file && file.type.startsWith('image/')) {
        readImageFile(file);
      }
    });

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
      const img = PENDING_IMAGE;
      const fname = PENDING_FILENAME;
      if (!q && !img) return;
      input.value = '';
      clearPendingImage();
      sendQuery(q, img, fname);
    }

    async function sendQuery(q, imageDataUrl = null, filename = '') {
      const chat = document.getElementById('chat');
      const u = document.createElement('div');
      u.className = 'msg user';
      if (imageDataUrl) {
        const imgEl = document.createElement('img');
        imgEl.className = 'msg-img';
        imgEl.src = imageDataUrl;
        imgEl.alt = filename || '发送的图片';
        imgEl.onclick = () => window.open(imageDataUrl, '_blank');
        u.appendChild(imgEl);
      }
      if (q) {
        const textEl = document.createElement('div');
        textEl.textContent = q;
        u.appendChild(textEl);
      }
      chat.appendChild(u);
      chat.scrollTop = chat.scrollHeight;

      let res;
      if (imageDataUrl) {
        res = await fetch('/api/ask', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: q, image: imageDataUrl, filename })
        });
      } else {
        res = await fetch('/api/ask?q=' + encodeURIComponent(q));
      }
      const data = await res.json();

      const b = document.createElement('div');
      b.className = 'msg bot';
      let html = `<div class="summary">${escapeHtml(data.summary || '').replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>')}</div>`;
      if (data.image_info) {
        const info = data.image_info;
        const dim = info.width && info.height ? `${info.width}×${info.height}` : '未知尺寸';
        if (info.ocr_text) {
          html += `<div class="ocr-box">📷 已接收图片（${escapeHtml(dim)}），离线 OCR（${escapeHtml(info.ocr_engine)}）识别文字：${escapeHtml(info.ocr_text)}</div>`;
        } else {
          html += `<div class="ocr-box">📷 已接收图片（${escapeHtml(dim)}）。当前环境未安装离线 OCR（如需自动识别卡图文字，可运行 <code>pip install rapidocr-onnxruntime</code>）。</div>`;
        }
      }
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

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/ask":
                self._send_json({"error": "Not Found"}, status=HTTPStatus.NOT_FOUND)
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw_body = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(raw_body.decode("utf-8"))
            except Exception:
                self._send_json({"error": "无效的 JSON 请求体"}, status=HTTPStatus.BAD_REQUEST)
                return

            query = str(payload.get("query", "")).strip()
            image_data = payload.get("image")
            top_k = int(payload.get("top_k", 6))

            image_info: dict[str, Any] | None = None
            if image_data:
                try:
                    image_info = inspect_and_ocr_image(str(image_data))
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
                    return

            combined_query = query
            if image_info and image_info.get("ocr_text"):
                combined_query = f"{query} {image_info['ocr_text']}".strip()

            if combined_query:
                resp = engine.answer(combined_query, top_k=max(1, min(top_k, 20)))
            else:
                resp = {
                    "mode": "image_only",
                    "query": "",
                    "summary": "已收到图片。当前未检测到可检索的文字，请补充你想咨询的规则问题或关键词（例如 `速攻`、`颜色条件`、`1-3.1`）。",
                    "items": [],
                    "references": [],
                }

            if image_info is not None:
                resp["image_info"] = image_info
            self._send_json(resp)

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
