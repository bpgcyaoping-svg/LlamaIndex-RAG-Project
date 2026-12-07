# Week4 作业（第一题 + 第二题）

## 目录

```
LlamaIndex-RAG-Project/
├── login_demo/                 # 第一题：Python 登录会话项目
│   ├── src/login_demo/session.py
│   ├── tests/auth/test_session.py
│   ├── docs/testing-guide.md   # 测试说明（迁移后已同步）
│   ├── docs/session-rules.md
│   └── .project-memory/memory.json   # 项目长期记忆持久化文件（运行时生成）
├── pi-memory/
│   └── project-memory.ts       # 第一题：pi 项目长期记忆扩展
├── q2_rag/                     # 第二题：LlamaIndex 混合检索 RAG
│   ├── corpus/                 # 6 个登录资料文件
│   ├── ingest.py               # 建库：分块 + 向量索引 + BM25 索引
│   ├── query.py                # 三路检索对比 + DeepSeek 带引用回答
│   ├── storage/                # 两路索引落盘目录
│   └── runs/                   # 实际运行日志
├── screenshots/                # 六张截图
└── tools/render_screenshot.py  # 日志转 PNG（生成截图用）
```

## 环境

- Python 3.12；RAG 依赖见 `q2_rag/requirements.txt`。
- 本次运行使用作业目录下的 `.venv`：
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r q2_rag\requirements.txt
  ```
- 生成模型读取仓库根目录 `.env` 中的 `DEEPSEEK_API_KEY`（代码不会打印密钥）。

---

## 第一题：为 pi 增加项目长期记忆

`pi-memory/project-memory.ts` 提供 5 个工具：

| 工具 | 作用 |
| --- | --- |
| `project_memory_write` | 写入一条项目记忆，返回实际保存路径 |
| `project_memory_read` | 按项目查找并读取（id / query / 全部） |
| `project_memory_update` | 更新记录（保留 created_at，revision + 1） |
| `project_memory_delete` | 删除记录 |
| `project_read_file` | 只读核对项目内文件（用于验证记忆是否过期） |

持久化位置：`login_demo/.project-memory/memory.json`。每次 pi 启动时，扩展会通过 `before_agent_start` 把记忆目录自动注入系统提示词。

### 复现三步验证

```powershell
cd LlamaIndex-RAG-Project/login_demo

# 步骤1：写入测试入口（新会话 q1-s1）
pi -p --no-skills --no-extensions --no-builtin-tools `
  -e ../pi-memory/project-memory.ts `
  --provider deepseek --model deepseek-v4-pro --thinking off --session-id q1-s1 `
  "读取 tests/test_session.py 和 docs/testing-guide.md，然后用 project_memory_write 写入测试路径与运行命令"

# 步骤2：关闭会话，启动全新会话 q1-s2 回读并核对
pi -p --no-skills --no-extensions --no-builtin-tools `
  -e ../pi-memory/project-memory.ts `
  --provider deepseek --model deepseek-v4-pro --thinking off --session-id q1-s2 `
  "从项目长期记忆查找会话测试入口，并用 project_read_file 核对文件是否存在"

# 步骤3：迁移测试后更新旧记忆
python -m pytest tests/auth/test_session.py -q
pi -p --no-skills --no-extensions --no-builtin-tools `
  -e ../pi-memory/project-memory.ts `
  --provider deepseek --model deepseek-v4-pro --thinking off --session-id q1-s3 `
  "测试已迁移到 tests/auth/test_session.py，运行命令已变，用 project_memory_update 更新 id=testing/session-entry"

# 再开一个全新会话 q1-s4 确认更新结果
pi -p --no-skills --no-extensions --no-builtin-tools `
  -e ../pi-memory/project-memory.ts `
  --provider deepseek --model deepseek-v4-pro --thinking off --session-id q1-s4 `
  "读取更新后的会话测试入口，并核对新文件"
```

### 实际结果

- 步骤1 写入 ID：`testing/session-entry`，保存路径：
  `LlamaIndex-RAG-Project/login_demo/.project-memory/memory.json`
- 步骤2 新会话成功读到 `tests/test_session.py` + `python -m pytest tests/test_session.py -q`，文件存在。
- 步骤3 迁移到 `tests/auth/test_session.py`，新命令 `python -m pytest tests/auth/test_session.py -q`，运行结果 `4 passed`；记忆更新为 revision 2，来源同步为 `tests/auth/test_session.py; docs/testing-guide.md`。

---

## 第二题：LlamaIndex 向量 + 关键词混合检索 RAG

### 建库

```powershell
cd LlamaIndex-RAG-Project
.\.venv\Scripts\python.exe q2_rag\ingest.py            # 首次
.\.venv\Scripts\python.exe q2_rag\ingest.py --overwrite # 资料更新后重建
```

- 读取 `q2_rag/corpus` 下 6 个登录资料（5 个 Markdown + 1 个 Python）。
- 分块：Markdown 按标题解析后 `SentenceSplitter(384/40)`；代码整文件成块。
- 索引：向量索引（`SimpleVectorStore`）+ BM25（jieba 分词）。
- 真实 Embedding：`BAAI/bge-small-zh-v1.5`，512 维，fastembed / ONNX 本地推理。
- 实际节点数：19；索引写入 `q2_rag/storage/`。

### 三路查询 + 回答

```powershell
.\.venv\Scripts\python.exe q2_rag\query.py
```

- 向量检索：`index.as_retriever(similarity_top_k=5)`
- BM25：jieba 分词 + `rank_bm25.BM25Okapi`
- RRF：`1 / (60 + rank)` 融合两路结果
- 生成：把混合检索证据交给 DeepSeek，要求只依据证据回答并保留 `[编号]` 引用。

实际回答（资料为 30 分钟时）：

> 登录会话的有效期是 30 分钟。[1][2]
> 引用：[1] docs/session-rules.md § 有效期长度；[2] app/session.py。

### 更新验证

把 `q2_rag/corpus/docs/session-rules.md`、`docs/faq.md`、`app/session.py` 中的 30 分钟改为 20 分钟，执行：

```powershell
.\.venv\Scripts\python.exe q2_rag\ingest.py --overwrite
.\.venv\Scripts\python.exe q2_rag\query.py
```

实际结果：

- 重建后节点数仍为 19，`storage/docstore.json` 中已无旧分块“30 分钟”。
- 同一问题回答：**登录会话的有效期是 20 分钟。[1][2]**
- 引用更新为 `docs/session-rules.md § 有效期长度` 与 `app/session.py`。

---

## 截图

| 文件 | 对应要求 |
| --- | --- |
| `screenshots/q1-01-memory-write.png` | 第一题 · 建库结果（写入记忆 + 实际保存路径） |
| `screenshots/q1-02-new-session-recall.png` | 第一题 · 新会话回读与核对 |
| `screenshots/q1-03-memory-updated.png` | 第一题 · 更新后的回答 |
| `screenshots/q2-01-index-build.png` | 第二题 · 建库结果（19 节点 + 带来源样例） |
| `screenshots/q2-02-three-way-answer.png` | 第二题 · 三路查询对比与回答 |
| `screenshots/q2-03-updated-answer.png` | 第二题 · 更新后的回答（20 分钟） |

截图由 `tools/render_screenshot.py` 将真实运行日志渲染为 PNG，未手写内容。
