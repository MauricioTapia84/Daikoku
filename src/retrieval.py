import logging
import re
import time
import unicodedata
from datetime import datetime, timezone
from typing import Iterable, Sequence

logging.getLogger("faiss").setLevel(logging.WARNING)
logging.getLogger("faiss.loader").setLevel(logging.WARNING)

_STOPWORDS = {
    "a", "al", "algo", "como", "con", "cual", "cuales", "de", "del", "desde",
    "donde", "el", "ella", "ellas", "ellos", "en", "entre", "es", "esta",
    "este", "esto", "la", "las", "lo", "los", "mas", "mi", "o", "para",
    "por", "que", "se", "su", "sus", "un", "una", "y", "what", "how", "does",
    "is", "the", "are", "for", "of", "to",
}
_TOKEN_ALIASES = {
    "agent": "agente",
    "agents": "agente",
    "aprende": "aprendizaje",
    "aprenden": "aprendizaje",
    "aprender": "aprendizaje",
    "capas": "capa",
    "deep": "profundo",
    "layers": "capa",
    "layer": "capa",
    "learn": "aprendizaje",
    "learning": "aprendizaje",
    "memory": "memoria",
    "memories": "memoria",
    "network": "red",
    "networks": "red",
    "neural": "neuronal",
    "neurons": "neurona",
    "neuronales": "neuronal",
    "neuronas": "neurona",
    "node": "nodo",
    "nodes": "nodo",
    "patterns": "patron",
    "patrones": "patron",
    "weight": "peso",
    "weights": "peso",
    "pesos": "peso",
    "retrieval": "recuperacion",
    "redes": "red",
    "separa": "separar",
    "separan": "separar",
    "separar": "separar",
    "short": "corto",
    "persistent": "persistente",
}
_SENTENCE_BOUNDARY = re.compile(
    r"[.!?](?:[\"')\]]*)?(?=\s+[A-ZÁÉÍÓÚÜÑ¿¡]|\s*$)"
)
_DISAMBIGUATION_MARKERS = (
    "may refer to",
    "puede referirse a",
    "puede hacer referencia a",
    "página de desambiguación",
)

try:
    import faiss  # type: ignore
except Exception:  # pragma: no cover - optional backend dependency
    faiss = None

try:
    import numpy as np  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    np = None

try:
    import chromadb  # type: ignore
except Exception:  # pragma: no cover - optional backend dependency
    chromadb = None

from .embeddings import cosine_similarity, embed_text, semantic_model_loaded
from .ingesta import chunk_text


def _normalize_tokens(text: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", (text or "").lower())
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    return {
        _TOKEN_ALIASES.get(token, token)
        for token in re.findall(r"[a-z]+", normalized)
        if len(token) > 2 and token not in _STOPWORDS
    }


class VectorStore:
    def __init__(self, documents: Sequence[str] | None = None, index_name: str = "daikoku_index"):
        self.index_name = index_name
        self.documents: list[dict] = []
        self.available_backends: list[str] = []
        if chromadb is not None:
            self.available_backends.append("chroma")
        if faiss is not None and np is not None:
            self.available_backends.append("faiss")
        self.available_backends.append("in_memory")
        if faiss is not None and np is not None:
            self.backend = "faiss"
        elif chromadb is not None:
            self.backend = "chroma"
        else:
            self.backend = "in_memory"
        self._faiss_index = None
        self._chroma_client = None
        if documents:
            self.add_documents(documents)

    def backend_info(self) -> dict:
        return {
            "backend": self.backend,
            "index_name": self.index_name,
            "document_count": self.document_count,
            "available_backends": list(dict.fromkeys(self.available_backends)),
            "standard_backend": "faiss" if self.backend == "faiss" else "chroma" if self.backend == "chroma" else "custom_similarity_index",
            "status": "ok" if self.documents else "ready",
        }

    @property
    def document_count(self) -> int:
        return len(self.documents)

    def index_summary(self) -> dict:
        sources = {}
        for document in self.documents:
            metadata = dict(document.get("metadata", {}) or {})
            source = metadata.get("source") or metadata.get("title") or "unknown"
            sources[source] = sources.get(source, 0) + 1
        return {
            "index_name": self.index_name,
            "document_count": self.document_count,
            "sources": sources,
        }

    def add_document(self, text: str, metadata: dict | None = None):
        cleaned_text = str(text or "").strip()
        if not cleaned_text:
            return

        normalized_metadata = {
            "source": "unknown",
            "title": "",
            "chunk_id": 0,
            "document_type": "text",
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }
        if metadata:
            normalized_metadata.update(dict(metadata))
        if not normalized_metadata.get("source") and normalized_metadata.get("title"):
            normalized_metadata["source"] = normalized_metadata["title"]

        embedding = embed_text(cleaned_text)
        self.documents.append({
            "text": cleaned_text,
            "metadata": normalized_metadata,
            "embedding": embedding,
        })

        if self.backend == "faiss" and np is not None and faiss is not None:
            if self._faiss_index is None:
                dimension = len(embedding)
                self._faiss_index = faiss.IndexFlatIP(dimension)
            vector = np.asarray([embedding], dtype="float32")
            self._faiss_index.add(vector)

    def add_documents(self, documents: Iterable[str]):
        for idx, document in enumerate(documents):
            if isinstance(document, dict):
                text = str(document.get("text", ""))
                metadata = dict(document.get("metadata", {}) or {})
                metadata.setdefault("chunk_id", idx)
            else:
                text = str(document)
                metadata = {"chunk_id": idx, "source": "inline_document"}
            self.add_document(text, metadata)

    def search(self, query: str, top_k: int = 3, min_score: float = 0.0) -> list[dict]:
        if not query or not str(query).strip() or not self.documents:
            return []

        query_text = str(query).strip()
        query_tokens = _normalize_tokens(query_text)
        query_embedding = embed_text(query_text)

        if self.backend == "faiss" and self._faiss_index is not None and np is not None:
            vector = np.asarray([query_embedding], dtype="float32")
            scores, indexes = self._faiss_index.search(vector, min(top_k, self.document_count))
            results = []
            for score, index in zip(scores[0], indexes[0]):
                if index < 0:
                    continue
                document = self.documents[int(index)]
                results.append({
                    "index": int(index),
                    "text": str(document.get("text", "") or ""),
                    "metadata": dict(document.get("metadata", {}) or {}),
                    "score": float(score),
                })
            faiss_results = [item for item in results if item["score"] >= min_score]
            if faiss_results:
                return faiss_results[:top_k]

        scored: list[dict] = []
        for index, document in enumerate(self.documents):
            text = str(document.get("text", "") or "")
            metadata = dict(document.get("metadata", {}) or {})
            score = cosine_similarity(query_embedding, document["embedding"])
            overlap = 0.0
            if query_tokens:
                text_tokens = _normalize_tokens(text)
                if text_tokens:
                    overlap = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
            relevance = max(score, overlap)
            scored.append({
                "index": index,
                "text": text,
                "metadata": metadata,
                "score": relevance,
            })

        scored.sort(key=lambda item: item["score"], reverse=True)
        filtered = [item for item in scored if item["score"] >= min_score]
        if not filtered and min_score > 0:
            return []
        if not filtered:
            filtered = scored
        return filtered[:top_k]

    def evaluate_query(self, query: str, top_k: int = 3, min_score: float = 0.0) -> dict:
        started = time.perf_counter()
        results = self.search(query, top_k=top_k, min_score=min_score)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        scores = [float(item.get("score", 0.0)) for item in results]
        return {
            "query": str(query or "").strip(),
            "result_count": len(results),
            "top_score": max(scores) if scores else 0.0,
            "avg_score": sum(scores) / len(scores) if scores else 0.0,
            "relevant": bool(results and results[0].get("score", 0.0) >= min_score),
            "index_summary": self.index_summary(),
            "backend": self.backend,
            "latency_ms": round(elapsed_ms, 3),
        }

    def _filter_external_candidates(
        self,
        results: Sequence[dict[str, str]],
        query: str,
        top_k: int = 2,
        max_chars: int = 600,
        min_overlap: float = 0.15,
    ) -> list[str]:
        if not results:
            return []

        query_tokens = _normalize_tokens(str(query or ""))
        generic_markers = (
            "wikipedia",
            "encyclopedia",
            "general information",
            "overview",
            "may refer to",
            "see also",
            "other uses",
        )
        normalized: list[tuple[str, int]] = []
        seen: set[str] = set()

        for item in results[: max(2, top_k * 4)]:
            title = str(item.get("title", "") or "").strip()
            snippet = " ".join(str(item.get("snippet", "") or "").split())
            if not title and not snippet:
                continue
            sentence_boundaries = list(_SENTENCE_BOUNDARY.finditer(snippet))
            if not sentence_boundaries:
                continue
            snippet = snippet[: sentence_boundaries[-1].end()].rstrip()
            text = f"{title}: {snippet}" if title else snippet
            if not text or text in seen:
                continue

            lowered = text.lower()
            if any(marker in lowered for marker in _DISAMBIGUATION_MARKERS):
                continue
            if any(marker in lowered for marker in generic_markers):
                if not query_tokens or not query_tokens.intersection(_normalize_tokens(text)):
                    continue

            if query_tokens:
                text_tokens = _normalize_tokens(text)
                overlap = len(query_tokens & text_tokens) / max(len(query_tokens), 1)
                if overlap < min_overlap:
                    continue

            seen.add(text)
            normalized.append((text, len(title) + 2 if title else 0))

        compact: list[str] = []
        current_chars = 0
        for entry, content_offset in normalized[:top_k]:
            if current_chars + len(entry) > max_chars:
                remaining = max_chars - current_chars
                if remaining <= content_offset:
                    break
                truncated = entry[:remaining]
                sentence_boundaries = [
                    match.end()
                    for match in _SENTENCE_BOUNDARY.finditer(truncated)
                    if match.end() > content_offset
                ]
                if sentence_boundaries:
                    compact.append(truncated[: sentence_boundaries[-1]].rstrip())
                break
            compact.append(entry)
            current_chars += len(entry)
        return compact

    def compare_backends(self, queries: Sequence[str], top_k: int = 3, min_score: float = 0.0) -> list[dict]:
        if not queries or not self.documents:
            return []

        original_backend = self.backend
        comparisons: list[dict] = []
        for backend_name in list(dict.fromkeys(self.available_backends + ["in_memory"])):
            if backend_name not in self.available_backends and backend_name != "in_memory":
                continue
            self.backend = backend_name
            evaluations = [self.evaluate_query(query, top_k=top_k, min_score=min_score) for query in queries]
            comparisons.append({
                "backend": backend_name,
                "query_count": len(queries),
                "result_count": sum(item["result_count"] for item in evaluations),
                "avg_top_score": round(sum(item["top_score"] for item in evaluations) / len(evaluations), 4) if evaluations else 0.0,
                "avg_latency_ms": round(sum(item.get("latency_ms", 0.0) for item in evaluations) / len(evaluations), 3) if evaluations else 0.0,
                "evaluations": evaluations,
            })
        self.backend = original_backend
        return comparisons

    def compare_top_k(self, queries: Sequence[str], top_k_values: Sequence[int], min_score: float = 0.0) -> list[dict]:
        if not queries:
            return []

        comparisons: list[dict] = []
        for top_k in sorted({int(value) for value in top_k_values if int(value) > 0}):
            evaluations = [self.evaluate_query(query, top_k=top_k, min_score=min_score) for query in queries]
            comparisons.append({
                "top_k": top_k,
                "query_count": len(queries),
                "result_count": sum(item["result_count"] for item in evaluations),
                "avg_top_score": round(sum(item["top_score"] for item in evaluations) / len(evaluations), 4) if evaluations else 0.0,
                "avg_latency_ms": round(sum(item.get("latency_ms", 0.0) for item in evaluations) / len(evaluations), 3) if evaluations else 0.0,
                "evaluations": evaluations,
            })
        return comparisons

    def compare_chunk_sizes(
        self,
        queries: Sequence[str],
        chunk_sizes: Sequence[int],
        top_k: int = 3,
        min_score: float = 0.0,
    ) -> list[dict]:
        if not queries or not self.documents:
            return []

        comparisons: list[dict] = []
        for chunk_size in sorted({int(value) for value in chunk_sizes if int(value) > 0}):
            fragments: list[str] = []
            for document in self.documents:
                text = str(document.get("text", "") or "")
                if not text:
                    continue
                fragments.extend(chunk_text(text, chunk_size=chunk_size, overlap=max(0, chunk_size // 5)))

            temporary_store = VectorStore(fragments)
            evaluations = [temporary_store.evaluate_query(query, top_k=top_k, min_score=min_score) for query in queries]
            comparisons.append({
                "chunk_size": chunk_size,
                "query_count": len(queries),
                "result_count": sum(item["result_count"] for item in evaluations),
                "avg_top_score": round(sum(item["top_score"] for item in evaluations) / len(evaluations), 4) if evaluations else 0.0,
                "avg_latency_ms": round(sum(item.get("latency_ms", 0.0) for item in evaluations) / len(evaluations), 3) if evaluations else 0.0,
                "evaluations": evaluations,
            })
        return comparisons

    def benchmark_queries(self, queries: Sequence[str], top_k: int = 3, min_score: float = 0.0) -> list[dict]:
        evaluations = []
        for query in queries:
            evaluations.append(self.evaluate_query(query, top_k=top_k, min_score=min_score))
        return evaluations

    def hybrid_search(self, query: str, top_k: int = 3, min_score: float = 0.0, lambda_diversity: float = 0.65) -> list[dict]:
        if not query or not str(query).strip() or not self.documents:
            return []

        semantic_results = self.search(query, top_k=self.document_count, min_score=0.0)
        query_tokens = _normalize_tokens(query)
        semantic_model_available = semantic_model_loaded()

        candidates = []
        for result in semantic_results:
            text = str(result.get("text", ""))
            text_tokens = _normalize_tokens(text)
            lexical_score = (
                len(query_tokens & text_tokens) / max(len(query_tokens), 1)
                if query_tokens and text_tokens
                else 0.0
            )
            semantic_score = float(result.get("score", 0.0))
            if lexical_score == 0.0 and (semantic_score == 0.0 or not semantic_model_available):
                continue
            combined_score = (0.3 * semantic_score) + (0.7 * lexical_score)

            candidate = dict(result)
            candidate["semantic_score"] = round(semantic_score, 6)
            candidate["lexical_score"] = round(lexical_score, 6)
            candidate["score"] = round(combined_score, 6)
            candidates.append(candidate)

        candidates.sort(key=lambda item: item["score"], reverse=True)
        reranked = mmr_rank(query, candidates, top_k=top_k, lambda_diversity=lambda_diversity)
        return [item for item in reranked if item["score"] > 0.0 and item["score"] >= min_score][:top_k]

    def compress_fragments(self, fragments: Sequence[dict], max_chars: int = 1200) -> list[dict]:
        """Extrae fragmentos relevantes sin perder metadata obligatoria y limita el contexto total."""
        compact = []
        remaining = max(1, int(max_chars))
        for fragment in fragments:
            if remaining <= 0:
                break
            text = " ".join(str(fragment.get("text", "") or "").split())
            if not text:
                continue
            kept = text if len(text) <= remaining else text[:remaining].rsplit(" ", 1)[0] + "..."
            item = dict(fragment)
            item["text"] = kept
            item["metadata"] = dict(fragment.get("metadata", {}) or {})
            compact.append(item)
            remaining -= len(kept)
        return compact


def _text_similarity(left: str, right: str) -> float:
    left_tokens = _normalize_tokens(left)
    right_tokens = _normalize_tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / max(len(left_tokens), 1)


def mmr_rank(query: str, candidates: Sequence[dict], top_k: int = 3, lambda_diversity: float = 0.5) -> list[dict]:
    if not candidates:
        return []

    remaining = [dict(candidate) for candidate in candidates]
    selected: list[dict] = []

    while remaining and len(selected) < max(1, top_k):
        best_index = 0
        best_score = -float("inf")
        for index, candidate in enumerate(remaining):
            relevance = float(candidate.get("score", 0.0))
            max_similarity = max(
                (_text_similarity(candidate.get("text", ""), chosen.get("text", "")) for chosen in selected),
                default=0.0,
            )
            mmr_score = (lambda_diversity * relevance) - ((1.0 - lambda_diversity) * max_similarity)
            if mmr_score > best_score:
                best_score = mmr_score
                best_index = index

        selected.append(remaining.pop(best_index))
    return selected


def grade_retrieval(query: str, context_items: Sequence[str]) -> dict:
    query_tokens = _normalize_tokens(query)
    scores = []
    for item in context_items:
        item_tokens = _normalize_tokens(str(item))
        if query_tokens and item_tokens:
            scores.append(len(query_tokens & item_tokens) / max(len(query_tokens), 1))

    score = max(scores, default=0.0)
    return {
        "score": round(float(score), 6),
        "sufficient": bool(context_items) and score >= 0.15,
        "result_count": len(context_items),
    }


def rewrite_query(question: str, history: Sequence[str] | None = None) -> str:
    rewritten = " ".join(str(question).strip().split())
    terms = []
    for message in list(history or [])[-3:]:
        terms.extend(_normalize_tokens(str(message)))

    unique_terms = list(dict.fromkeys(terms))
    current_terms = _normalize_tokens(rewritten)
    missing = [term for term in unique_terms if term not in current_terms][:4]
    if missing:
        rewritten = f"{rewritten} contexto: {' '.join(missing)}"
    return rewritten
