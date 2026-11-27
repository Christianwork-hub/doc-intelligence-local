"""RAGAS evaluation pipeline.

Usage:
    python -m app.evaluation.ragas_eval --golden tests/golden/golden_set.json

Outputs:
  - Console table with per-metric scores.
  - JSON report in data/eval_report.json.

Metrics evaluated:
  - faithfulness (answer supported by context)
  - answer_relevancy (answer addresses the question)
  - context_precision (top chunks are relevant)

For the judge LLM we use the local Ollama model (noisier but free).
To use a cloud model, set OPENAI_API_KEY in .env.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.rag.pipeline import run_rag_query

configure_logging()
logger = get_logger(__name__)


def load_golden_set(path: str) -> list[dict]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_evaluation(golden_path: str) -> dict:
    golden = load_golden_set(golden_path)
    logger.info("eval.start", samples=len(golden))

    questions, answers, contexts, ground_truths, refused_flags = [], [], [], [], []

    for item in golden:
        q = item["question"]
        gt = item["ground_truth"]

        result = run_rag_query(question=q)
        ctx = [s.chunk_text for s in result.sources] if result.sources else [""]

        questions.append(q)
        answers.append(result.answer)
        contexts.append(ctx)
        ground_truths.append(gt)
        refused_flags.append(result.refused)

        logger.info("eval.sample", question=q[:60], confidence=result.confidence, refused=result.refused)
        time.sleep(1)  # be gentle with Ollama

    # Build RAGAS dataset
    try:
        from datasets import Dataset
        from ragas import RunConfig, evaluate
        from ragas.metrics import answer_relevancy, context_precision, faithfulness

        ds = Dataset.from_dict({
            "question": questions,
            "answer": answers,
            "contexts": contexts,
            "ground_truth": ground_truths,
        })

        # Use Ollama as judge LLM via langchain-ollama
        from langchain_ollama import ChatOllama, OllamaEmbeddings
        s = get_settings()
        judge_llm = ChatOllama(model=s.ollama_llm_model, base_url=s.ollama_base_url, temperature=0)
        judge_emb = OllamaEmbeddings(model=s.ollama_embed_model, base_url=s.ollama_base_url)

        scores = evaluate(
            ds,
            metrics=[faithfulness, answer_relevancy, context_precision],
            llm=judge_llm,
            embeddings=judge_emb,
            run_config=RunConfig(timeout=180, max_workers=2, max_retries=2, max_wait=5),
        )

        def _mean_score(values: object) -> float | None:
            if isinstance(values, (int, float)):
                return None if math.isnan(values) else round(float(values), 4)
            if isinstance(values, list):
                valid = [float(v) for v in values if v is not None and not math.isnan(float(v))]
                return round(sum(valid) / len(valid), 4) if valid else None
            return None

        report = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "samples": len(golden),
            "faithfulness": _mean_score(scores["faithfulness"]),
            "answer_relevancy": _mean_score(scores["answer_relevancy"]),
            "context_precision": _mean_score(scores["context_precision"]),
        }

    except ImportError:
        logger.warning("ragas not installed — running simple accuracy eval only")
        # Simple pass/fail: check refusal alignment and ground truth keyword overlap
        hits = 0
        for item, ans, gt, refused in zip(golden, answers, ground_truths, refused_flags, strict=True):
            if item.get("expected_refused", False):
                if refused:
                    hits += 1
            else:
                keywords = gt.lower().split()[:5]
                if not refused and any(kw in ans.lower() for kw in keywords):
                    hits += 1
        report = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "samples": len(golden),
            "simple_hit_rate": round(hits / max(len(golden), 1), 3),
            "note": "Install ragas[extra] for full metrics",
        }

    # Print report
    print("\n" + "=" * 50)
    print("RAGAS EVALUATION REPORT")
    print("=" * 50)
    for k, v in report.items():
        print(f"  {k:<25} {v}")
    print("=" * 50 + "\n")

    # Save report
    report_path = Path("data/eval_report.json")
    report_path.parent.mkdir(exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    logger.info("eval.report_saved", path=str(report_path))

    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--golden", default="tests/golden/golden_set.json")
    args = parser.parse_args()
    run_evaluation(args.golden)
