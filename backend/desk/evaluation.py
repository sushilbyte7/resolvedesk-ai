"""AI-quality evaluation: RAGAS-style metrics computed locally.

RAGAS proper judges answers with an LLM, which needs an API key this
project does not assume. So the four RAGAS metric ideas are computed here
with the same embedding model used for retrieval, and labelled honestly
as "ragas-style-local" everywhere they are shown:

- faithfulness: share of answer sentences supported by a retrieved
  context (embedding similarity above a threshold).
- answer_relevancy: cosine similarity between question and answer.
- context_precision: rank-weighted share of retrieved contexts that are
  relevant (the expected article, or a resolved ticket from its category).
- context_recall: share of ground-truth sentences covered by some
  retrieved context.

Nothing is invented: every number comes from the live retriever and the
fixed question set in desk/evalset.py.

Phase 3 adds the real RAGAS path: if GEMINI_API_KEY is set AND the
optional ragas package is installed (backend/requirements-eval.txt),
run_evaluation() scores with the actual RAGAS library using Gemini as
the judge LLM, and the run is labelled "ragas-gemini". Without either,
it falls back to the local metrics above, labelled "ragas-style-local".
The ragas path is code-complete but was not live-tested in this
environment (no API key available); the local path is the verified one.
"""
import re

from django.conf import settings

from . import embeddings, services
from .evalset import EVAL_SET
from .models import EvalResult, EvalRun, KnowledgeArticle

SUPPORT_THRESHOLD = 0.45


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 15]


def _supported_share(sentences, context_vectors) -> float:
    if not sentences or not context_vectors:
        return 0.0
    vectors = embeddings.embed(sentences)
    supported = sum(
        1 for v in vectors
        if max(embeddings.cosine(v, c) for c in context_vectors) >= SUPPORT_THRESHOLD)
    return supported / len(sentences)


def _ragas_available() -> bool:
    if not settings.GEMINI_API_KEY:
        return False
    try:
        import ragas  # noqa: F401
        return True
    except ImportError:
        return False


def _run_ragas_evaluation() -> EvalRun:
    """Real RAGAS with a Gemini judge. Only called when GEMINI_API_KEY is
    set and ragas is installed (requirements-eval.txt). Code-complete but
    NOT live-tested here — no key was available in this environment."""
    from langchain_google_genai import ChatGoogleGenerativeAI
    from ragas import EvaluationDataset, SingleTurnSample, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import (Faithfulness, LLMContextPrecisionWithReference,
                               LLMContextRecall, ResponseRelevancy)
    from langchain_community.embeddings import HuggingFaceEmbeddings

    judge = LangchainLLMWrapper(ChatGoogleGenerativeAI(
        model="gemini-2.5-flash", google_api_key=settings.GEMINI_API_KEY))
    embedder = LangchainEmbeddingsWrapper(
        HuggingFaceEmbeddings(model_name=settings.EMBEDDING_MODEL))

    samples, pending = [], []
    retriever_name = ""
    for item in EVAL_SET:
        hits, retriever_name = services.search_with_fallback(
            item["question"], top_k=4)
        answer = services.compose_answer(hits, query=item["question"])
        contexts = [h["body"] for h in hits if h.get("body")]
        samples.append(SingleTurnSample(
            user_input=item["question"], response=answer,
            retrieved_contexts=contexts, reference=item["ground_truth"]))
        pending.append((item, answer, hits))

    result = evaluate(
        dataset=EvaluationDataset(samples=samples),
        metrics=[Faithfulness(), ResponseRelevancy(),
                 LLMContextPrecisionWithReference(), LLMContextRecall()],
        llm=judge, embeddings=embedder)
    frame = result.to_pandas()

    def col(name, i):
        value = frame[name].iloc[i]
        return round(float(value), 3) if value == value else 0.0  # NaN guard

    totals = {"faithfulness": 0.0, "answer_relevancy": 0.0,
              "context_precision": 0.0, "context_recall": 0.0}
    results = []
    for i, (item, answer, hits) in enumerate(pending):
        scores = {
            "faithfulness": col("faithfulness", i),
            "answer_relevancy": col("answer_relevancy", i),
            "context_precision": col("llm_context_precision_with_reference", i),
            "context_recall": col("context_recall", i),
        }
        for key, value in scores.items():
            totals[key] += value
        results.append(EvalResult(
            question=item["question"], ground_truth=item["ground_truth"],
            answer=answer,
            sources=[{"kind": h["kind"], "id": h["id"], "title": h["title"],
                      "score": h["score"], "relevant": False} for h in hits],
            **scores))
    n = len(EVAL_SET) or 1
    metrics = {key: round(value / n, 3) for key, value in totals.items()}
    metrics["questions"] = len(EVAL_SET)
    run = EvalRun.objects.create(
        method="ragas-gemini", retriever=retriever_name,
        embedding_model=settings.EMBEDDING_MODEL, metrics=metrics)
    for result_row in results:
        result_row.run = run
    EvalResult.objects.bulk_create(results)
    return run


def run_evaluation() -> EvalRun:
    if _ragas_available():
        return _run_ragas_evaluation()
    return _run_local_evaluation()


def _run_local_evaluation() -> EvalRun:
    article_categories = {a.title: a.category for a in KnowledgeArticle.objects.all()}
    pending_results = []
    retriever_name = ""
    totals = {"faithfulness": 0.0, "answer_relevancy": 0.0,
              "context_precision": 0.0, "context_recall": 0.0}

    for item in EVAL_SET:
        hits, retriever_name = services.search_with_fallback(item["question"], top_k=4)
        answer = services.compose_answer(hits, query=item["question"])
        expected_category = article_categories.get(item["expected_article"], "")

        def relevant(hit):
            if hit["kind"] == "article":
                return hit["title"] == item["expected_article"]
            return bool(expected_category) and hit.get("category") == expected_category

        # Rank-weighted precision, the way RAGAS defines context precision.
        rel = [1 if relevant(h) else 0 for h in hits]
        if sum(rel):
            precision = sum(
                (sum(rel[:k + 1]) / (k + 1)) * rel[k] for k in range(len(rel))
            ) / sum(rel)
        else:
            precision = 0.0

        contexts = [h["body"] for h in hits if h.get("body")]
        context_vectors = embeddings.embed(contexts) if contexts else []
        faithfulness = _supported_share(_sentences(answer), context_vectors)
        recall = _supported_share(_sentences(item["ground_truth"]), context_vectors)
        relevancy = max(0.0, embeddings.cosine(
            embeddings.embed_one(item["question"]),
            embeddings.embed_one(answer))) if answer else 0.0

        scores = {
            "faithfulness": round(faithfulness, 3),
            "answer_relevancy": round(relevancy, 3),
            "context_precision": round(precision, 3),
            "context_recall": round(recall, 3),
        }
        for key, value in scores.items():
            totals[key] += value
        pending_results.append(EvalResult(
            question=item["question"],
            ground_truth=item["ground_truth"],
            answer=answer,
            sources=[{"kind": h["kind"], "id": h["id"], "title": h["title"],
                      "score": h["score"], "relevant": bool(relevant(h))}
                     for h in hits],
            **scores,
        ))

    n = len(EVAL_SET) or 1
    metrics = {key: round(value / n, 3) for key, value in totals.items()}
    metrics["questions"] = len(EVAL_SET)
    # Persist only once complete, so "latest run" never shows a half-run.
    run = EvalRun.objects.create(
        method="ragas-style-local",
        retriever=retriever_name,
        embedding_model=settings.EMBEDDING_MODEL,
        metrics=metrics,
    )
    for result in pending_results:
        result.run = run
    EvalResult.objects.bulk_create(pending_results)
    return run


def serialize_run(run: EvalRun) -> dict:
    return {
        "id": run.id,
        "created_at": run.created_at.isoformat(),
        "method": run.method,
        "retriever": run.retriever,
        "embedding_model": run.embedding_model,
        "metrics": run.metrics,
        "results": [
            {
                "question": r.question,
                "ground_truth": r.ground_truth,
                "answer": r.answer,
                "sources": r.sources,
                "faithfulness": r.faithfulness,
                "answer_relevancy": r.answer_relevancy,
                "context_precision": r.context_precision,
                "context_recall": r.context_recall,
            }
            for r in run.results.all()
        ],
    }
