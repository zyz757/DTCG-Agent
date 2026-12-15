# DTCG-Agent（数码宝贝卡牌对战综合规则 V2.3 离线规则处理机器人）

针对《数码宝贝卡牌对战综合规则 V2.3》（`数码宝贝卡牌对战综合规则V2.3.pdf`）构建的纯本地离线规则处理机器人，同时提供 **Web 聊天界面** 和 **CLI 命令行**，无需任何外部 API Key。

## 核心功能

- **PDF 结构化解析**：自动解析全书 17 个章节、所有编号条款、第 15 章关键词效果及条款间交叉引用（如 `详见 10-5`），缓存为 `data/rules_v2_3.json`。
- **条款号精准查询**：输入 `1-3.1`、`10-5`、`14-8-2` 等编号，直接返回该条款、全部子条款、层级路径与关联条款。
- **关键词效果直达**：输入 `速攻`、`贯通`、`超频`、`冰装` 等，直接返回第 15 章完整规则说明。
- **纯本地中文 BM25 检索**：结合 DTCG 领域词表与中文 bigram 分词，支持自然语言规则提问（如“颜色条件怎么满足”、“同时诱发怎么处理”）。
- **Web 聊天界面 + CLI**：左侧可快速浏览全部章节与关键词效果，点击条款号或关联引用可直接追问展开。

## 快速开始

安装依赖（仅需 `pymupdf`）：

```bash
pip install -r requirements.txt
```

1. **解析规则 PDF（首次运行也会自动触发）**：
   ```bash
   python main.py parse
   ```

2. **启动本地 Web 聊天界面**：
   ```bash
   python main.py web
   # 浏览器打开 http://127.0.0.1:8000
   ```

3. **启动交互式 CLI**：
   ```bash
   python main.py cli
   ```

4. **单次命令行查询**：
   ```bash
   python main.py ask 冰装
   python main.py ask 1-3.1
   python main.py ask 颜色条件怎么满足
   ```

## 运行测试

```bash
python -m unittest discover -s tests -v
```
