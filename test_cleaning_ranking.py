from festo_rag_indexer import build_festo_kb
from reranker import reranker
from qdrant_client.models import Filter, FieldCondition, MatchAny

client, embedder = build_festo_kb()

query = "clean the EGSL with a soft cloth cleaning agents gentle detergent service and maintenance"
q_vec = embedder.embed([query])[0]
doc_filter = Filter(must=[FieldCondition(key="source", match=MatchAny(any=["8074718g1.pdf"]))])
hits = client.query_points(collection_name="festo_egsl_docs", query=q_vec, query_filter=doc_filter, limit=6).points
candidates = [{"id": h.id, "title": f"{h.payload.get('source')} - Sayfa {h.payload.get('page')}", "text": h.payload.get("text", ""), "source": h.payload.get("source"), "page": h.payload.get("page"), "score": float(h.score)} for h in hits]
ranked = reranker.rerank(query, candidates, top_k=3)

print("=== RETRIEVAL RESULTS FOR RAY KIRLENMESI ===")
for r in ranked:
    print(r["title"], "-->", r.get("rerank_confidence_pct"))
    print("Text:", r["text"][:160])
