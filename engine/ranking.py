"""Hybrid ranking: BM25 keyword matching fused with chunked embedding similarity.
Used by both the app and the evaluation harness."""
import math
import re
from collections import Counter

from engine.parser import clean_text
from engine.similarity import calculate_similarity, generate_embeddings


def bm25_scores(job, resumes, k1=1.5, b=0.75):
    """Keyword-matching scores (Okapi BM25), one per resume."""
    def tokens(text):
        return re.findall(r"[a-z0-9+#]+", text.lower())

    docs = [Counter(tokens(r)) for r in resumes]
    lengths = [sum(d.values()) for d in docs]
    average = sum(lengths) / len(lengths)
    scores = [0.0] * len(docs)
    for term in set(tokens(job)):
        containing = sum(1 for d in docs if term in d)
        if not containing:
            continue
        idf = math.log(1 + (len(docs) - containing + 0.5) / (containing + 0.5))
        for i, doc in enumerate(docs):
            tf = doc[term]
            scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[i] / average))
    return scores


def split_into_chunks(model, text, overlap=50):
    """Split text into overlapping windows that each fit the model's input limit."""
    size = model.max_seq_length - 2  # room for the start and end tokens
    offsets = model.tokenizer(
        text, add_special_tokens=False, return_offsets_mapping=True, verbose=False
    )["offset_mapping"]
    chunks = []
    for start in range(0, len(offsets), size - overlap):
        window = offsets[start:start + size]
        chunks.append(text[window[0][0]:window[-1][1]])
        if start + size >= len(offsets):
            break
    return chunks or [text]


def chunk_similarities(model, job, resumes):
    """Cosine similarity of the job to every chunk of each resume."""
    job_embedding = generate_embeddings(model, [job])[0]
    return [
        calculate_similarity(job_embedding, generate_embeddings(model, split_into_chunks(model, clean_text(r))))
        for r in resumes
    ]


def mean_similarity(model, job, resumes):
    """One score per resume: the average similarity of its chunks."""
    return [float(sum(s) / len(s)) for s in chunk_similarities(model, job, resumes)]


def reciprocal_rank_fusion(score_lists, k=60):
    """Combine several scorings by rank, so their scales do not matter."""
    fused = [0.0] * len(score_lists[0])
    for scores in score_lists:
        ranked = sorted(range(len(scores)), key=lambda i: -scores[i])
        for position, i in enumerate(ranked, start=1):
            fused[i] += 1 / (k + position)
    return fused


def hybrid_rank(model, job, resumes):
    """Return (fused scores for ordering, similarity scores for display)."""
    similarity = mean_similarity(model, job, resumes)
    fused = reciprocal_rank_fusion([bm25_scores(job, resumes), similarity])
    # Rank fusion ties often (1st+2nd equals 2nd+1st): the more similar resume wins.
    # The nudge is far smaller than the gap between any two different fused scores.
    return [f + 1e-9 * s for f, s in zip(fused, similarity)], similarity
