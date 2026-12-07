"""查询对比：向量 / BM25 / RRF 混合三路检索 + 带来源引用的真实模型回答。

用法：
  python query.py                 # 三路 Top5 + 混合检索回答
  python query.py --no-llm        # 只做三路检索
"""

from __future__ import annotations

import argparse
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import jieba
from llama_index.core import Settings, StorageContext, load_index_from_storage
from llama_index.core.schema import NodeWithScore, TextNode
from rank_bm25 import BM25Okapi

from config import QUESTION, STORAGE, deepseek_settings
from local_embed import LocalBgeEmbedding

jieba.setLogLevel(60)
BM25_FILE = "bm25_nodes.pkl"
TOP_K = 5


def tokenize(text: str) -> list[str]:
    return [token for token in jieba.lcut(text.lower()) if token.strip()]


class BM25Retriever:
    def __init__(self, nodes: list[TextNode]) -> None:
        self.nodes = nodes
        self.bm25 = BM25Okapi([tokenize(node.text) for node in nodes])

    def retrieve(self, query: str, top_k: int = TOP_K) -> list[NodeWithScore]:
        scores = self.bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [NodeWithScore(node=self.nodes[i], score=float(scores[i])) for i in order]


def rrf_fuse(result_lists, top_k: int = TOP_K, k: int = 60):
    fused: dict[str, float] = {}
    keep: dict[str, TextNode] = {}
    for results in result_lists:
        for rank, item in enumerate(results, 1):
            key = item.node.node_id
            fused[key] = fused.get(key, 0.0) + 1.0 / (k + rank)
            keep.setdefault(key, item.node)
    order = sorted(fused.items(), key=lambda pair: pair[1], reverse=True)[:top_k]
    return [NodeWithScore(node=keep[key], score=score) for key, score in order]


def load():
    embed_model = LocalBgeEmbedding()
    Settings.embed_model = embed_model
    ctx = StorageContext.from_defaults(persist_dir=str(STORAGE))
    index = load_index_from_storage(ctx, embed_model=embed_model)
    nodes = pickle.loads((STORAGE / BM25_FILE).read_bytes())
    return index, BM25Retriever(nodes)


def show(title: str, results: list[NodeWithScore]) -> None:
    print(f"\n--- {title} ---")
    for rank, item in enumerate(results, 1):
        meta = item.node.metadata
        snippet = " ".join(item.node.text.split())[:160]
        print(f"{rank}. score={item.score:.4f} | {meta.get('file_path')} § {meta.get('heading')}")
        print(f"   {snippet}{'…' if len(snippet) >= 160 else ''}")


def build_prompt(question: str, results: list[NodeWithScore]) -> str:
    blocks = []
    for index, item in enumerate(results, 1):
        meta = item.node.metadata
        blocks.append(
            f"[{index}] 来源：{meta.get('file_path')} § {meta.get('heading')}\n{item.node.text.strip()}"
        )
    evidence = "\n\n".join(blocks)
    return (
        "你是项目问答助手。只能依据下面的证据回答，不得使用证据之外的知识。\n"
        "回答要求：\n"
        "1. 先给一句直接答案；\n"
        "2. 每个结论后面用 [编号] 标注证据；\n"
        "3. 如果证据不足，明确说「资料中没有找到」。\n\n"
        f"问题：{question}\n\n证据：\n{evidence}\n"
    )


def answer(question: str, results: list[NodeWithScore]) -> str:
    key, base, model = deepseek_settings()
    from openai import OpenAI

    client = OpenAI(api_key=key, base_url=base)
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "你只依据给定证据作答，并保留编号引用。"},
            {"role": "user", "content": build_prompt(question, results)},
        ],
        temperature=0.0,
    )
    return response.choices[0].message.content or ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--question", "-q", default=QUESTION)
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args()

    index, bm25 = load()
    question = args.question

    vector_hits = index.as_retriever(similarity_top_k=TOP_K).retrieve(question)
    bm25_hits = bm25.retrieve(question, TOP_K)
    hybrid_hits = rrf_fuse([vector_hits, bm25_hits], TOP_K)

    print(f"=== 查询：{question} ===")
    show("向量检索 Top5", vector_hits)
    show("BM25 关键词检索 Top5", bm25_hits)
    show("RRF 混合检索 Top5", hybrid_hits)

    if args.no_llm:
        return

    print("\n--- 混合检索生成回答（DeepSeek）---")
    text = answer(question, hybrid_hits)
    print(text.strip())
    print("\n--- 引用来源 ---")
    for rank, item in enumerate(hybrid_hits, 1):
        meta = item.node.metadata
        print(f"[{rank}] {meta.get('file_path')} § {meta.get('heading')}（score={item.score:.4f}）")


if __name__ == "__main__":
    main()
