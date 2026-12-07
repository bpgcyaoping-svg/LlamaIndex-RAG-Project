"""索引构建：读取登录资料 → 分块 → 向量索引 + BM25 索引 → 落盘。

用法：
  python ingest.py            # 首次建库
  python ingest.py --overwrite  # 资料更新后重建（旧分块随存储目录一起被替换）
"""

from __future__ import annotations

import argparse
import pickle
import re
import shutil
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from llama_index.core import Document, Settings, SimpleDirectoryReader, StorageContext, VectorStoreIndex
from llama_index.core.node_parser import MarkdownNodeParser, SentenceSplitter
from llama_index.core.schema import TextNode
from llama_index.core.vector_stores import SimpleVectorStore

from config import CORPUS, EMBED_DIM, EMBED_MODEL, STORAGE
from local_embed import LocalBgeEmbedding

BM25_FILE = "bm25_nodes.pkl"


def strip_frontmatter(text: str) -> tuple[str, dict[str, str]]:
    """去掉 Markdown 开头的 YAML frontmatter，并把字段并入元数据。"""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, flags=re.S)
    if not match:
        return text, {}
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip().strip("\"'")
    return text[match.end():], fields


def load_documents(corpus: Path):
    docs = SimpleDirectoryReader(
        input_dir=str(corpus),
        recursive=True,
        required_exts=[".md", ".py"],
        filename_as_id=True,
    ).load_data()
    cleaned_docs = []
    for doc in docs:
        rel = Path(doc.metadata.get("file_path", "")).resolve().relative_to(corpus.resolve())
        metadata = {**doc.metadata, "file_path": rel.as_posix(), "doc_type": "code" if rel.suffix == ".py" else "doc"}
        text = doc.text
        if rel.suffix == ".md":
            text, fields = strip_frontmatter(text)
            metadata.update(fields)
        cleaned_docs.append(Document(text=text, metadata=metadata))
    return cleaned_docs


def heading_of(text: str, header_path: str) -> str:
    first = text.strip().splitlines()[0] if text.strip() else ""
    match = re.match(r"^#{1,6}\s+(.*)$", first)
    own = match.group(1).strip() if match else ""
    parents = header_path.strip("/").replace("/", " > ")
    if parents and own:
        return f"{parents} > {own}"
    return own or parents or "(无标题)"


def chunk_documents(docs, chunk_size: int = 384, overlap: int = 40) -> list[TextNode]:
    markdown_parser = MarkdownNodeParser()
    splitter = SentenceSplitter(chunk_size=chunk_size, chunk_overlap=overlap)
    nodes: list[TextNode] = []
    for doc in docs:
        if doc.metadata.get("doc_type") == "code":
            nodes.append(
                TextNode(
                    text=doc.text,
                    metadata={**doc.metadata, "heading": "(整文件)", "header_path": ""},
                )
            )
            continue
        for section in markdown_parser.get_nodes_from_documents([doc]):
            header_path = section.metadata.get("header_path", "") or ""
            for sub in splitter.get_nodes_from_documents([section]) or [section]:
                sub.metadata = {
                    **doc.metadata,
                    "header_path": header_path,
                    "heading": heading_of(sub.text, header_path),
                }
                nodes.append(sub)
    return nodes


def build(nodes: list[TextNode], store_dir: Path, overwrite: bool) -> VectorStoreIndex:
    if store_dir.exists() and any(store_dir.iterdir()):
        if not overwrite:
            sys.exit(f"存储目录非空：{store_dir}；重建请加 --overwrite")
        shutil.rmtree(store_dir)
    embed_model = LocalBgeEmbedding()
    Settings.embed_model = embed_model
    store = SimpleVectorStore()
    index = VectorStoreIndex(
        nodes,
        storage_context=StorageContext.from_defaults(vector_store=store),
        embed_model=embed_model,
        show_progress=False,
    )
    store_dir.mkdir(parents=True, exist_ok=True)
    index.storage_context.persist(str(store_dir))
    (store_dir / BM25_FILE).write_bytes(pickle.dumps(nodes))
    return index


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    t0 = time.time()
    docs = load_documents(CORPUS)
    nodes = chunk_documents(docs)
    print(f"[资料] {len(docs)} 个文档，来源：{CORPUS}")
    for doc in docs:
        print(f"  - {doc.metadata['file_path']}（{doc.metadata['doc_type']}）")
    print(f"[分块] 节点数：{len(nodes)}")
    print(f"[Embedding] {EMBED_MODEL}（{EMBED_DIM} 维，本地 ONNX 真实向量）")

    build(nodes, STORAGE, args.overwrite)

    print(f"[完成] 向量索引 + BM25 索引已写入：{STORAGE}")
    print(f"[索引文件] {STORAGE / 'docstore.json'}")
    print(f"[索引文件] {STORAGE / 'default__vector_store.json'}")
    print(f"[索引文件] {STORAGE / BM25_FILE}")

    sample = next(
        (node for node in nodes if "登录会话有效期为" in node.text and "session-rules" in node.metadata.get("file_path", "")),
        next((node for node in nodes if "登录会话有效期为" in node.text), nodes[0]),
    )
    print("\n[分块样例]")
    print(f"  来源：{sample.metadata.get('file_path')} § {sample.metadata.get('heading')}")
    print("  内容：")
    for line in sample.text.strip().splitlines()[:12]:
        print(f"    {line}")
    print(f"\n[用时] {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
