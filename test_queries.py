from festo_rag_indexer import build_festo_kb
from reranker import reranker
from qdrant_client.models import Filter, FieldCondition, MatchAny

client, embedder = build_festo_kb()

queries = {
    "RAY_KIRLENMESI": {
        "docs": ["8074718g1.pdf", "562226.pdf"],
        "query": "Service and maintenance cleaning clean EGSL soft cloth gentle detergent lubricated for life no-load torque 0.09 Nm"
    },
    "LOKAL_KASINTI": {
        "docs": ["8074718g1.pdf", "562226.pdf"],
        "query": "tightening torque 5.9 Nm profile mounting screws centering sleeves parallelism 0.08 mm 0.1 mm"
    },
    "BOSLUK_ARTISI": {
        "docs": ["562226.pdf", "202983_documentation.pdf"],
        "query": "reversing backlash 50 um repetition accuracy 0.015 mm ball screw spindle nut wear"
    },
    "YAY_BASKI_SAPMASI": {
        "docs": ["562226.pdf", "202983_documentation.pdf"],
        "query": "maximum feed force Fx 150 N continuous feed force static holding torque 45 mm"
    }
}

for fault, qdata in queries.items():
    q = qdata["query"]
    target_docs = qdata["docs"]
    q_vec = embedder.embed([q])[0]
    doc_filter = Filter(must=[FieldCondition(key="source", match=MatchAny(any=target_docs))])
    hits = client.query_points(collection_name="festo_egsl_docs", query=q_vec, query_filter=doc_filter, limit=6).points
    candidates = [{"id": h.id, "title": f"{h.payload.get('source')} - Sayfa {h.payload.get('page')}", "text": h.payload.get("text", ""), "source": h.payload.get("source"), "page": h.payload.get("page"), "score": float(h.score)} for h in hits]
    ranked = reranker.rerank(q, candidates, top_k=2)
    print(f"\n=== Fault: {fault} ===")
    for r in ranked:
        print(f"  -> {r['title']} | {r['text'][:120]}...")
