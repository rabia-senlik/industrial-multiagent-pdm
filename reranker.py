"""
reranker.py
===========
Lokal ve Ultra Hafif Reranker Modülü (FlashRank - Cross-Encoder)
- İnternet gerektirmez, %100 yerel ve güvenli (On-Premise).
- ms-marco-TinyBERT-L-2-v2 modeli ile CPU üzerinde ~1 ms gecikmeyle çalışır.
- Qdrant'tan gelen aday sayfaları sorgu ile çapraz karşılaştırarak 
  gerçek anlamsal güven skorunu (0.00 - 1.00) hesaplar.
"""
import logging
from typing import List, Dict, Any

logger = logging.getLogger("IndustrialReranker")

_ranker_instance = None

def get_ranker():
    global _ranker_instance
    if _ranker_instance is None:
        try:
            from flashrank import Ranker
            # Hafif ve hızlı TinyBERT modeli
            _ranker_instance = Ranker(model_name="ms-marco-TinyBERT-L-2-v2", cache_dir="./.cache/flashrank")
        except Exception as e:
            logger.warning(f"FlashRank yüklenirken hata: {e}. Fallback devrede.")
            _ranker_instance = False
    return _ranker_instance

class IndustrialReranker:
    def __init__(self):
        self.ranker = get_ranker()

    def rerank(self, query: str, candidates: List[Dict[str, Any]], top_k: int = 2) -> List[Dict[str, Any]]:
        """
        Qdrant'tan gelen aday dokümanları Cross-Encoder ile yeniden sıralar.
        """
        if not candidates:
            return []

        if not self.ranker:
            # Fallback: FlashRank yoksa Qdrant hibrit skoruna göre ilk top_k'yı dön
            sorted_candidates = sorted(candidates, key=lambda x: x.get("hybrid_score", 0.0), reverse=True)
            for c in sorted_candidates:
                c["rerank_score"] = c.get("hybrid_score", 0.85)
                c["rerank_confidence_pct"] = round(c["rerank_score"] * 100, 1)
            return sorted_candidates[:top_k]

        try:
            from flashrank import RerankRequest

            passages = []
            for i, cand in enumerate(candidates):
                passages.append({
                    "id": i,
                    "text": f"{cand.get('title', '')}\n{cand.get('content', '')}",
                    "metadata": cand
                })

            rerank_request = RerankRequest(query=query, passages=passages)
            ranked_results = self.ranker.rerank(rerank_request)

            final_results = []
            for item in ranked_results[:top_k]:
                idx = item["id"]
                original_cand = candidates[idx].copy()
                raw_score = float(item["score"])
                original_cand["rerank_score"] = round(raw_score, 4)
                original_cand["rerank_confidence_pct"] = round(raw_score * 100, 1)
                final_results.append(original_cand)

            return final_results

        except Exception as e:
            logger.error(f"Reranking sırasında hata: {e}")
            # Fallback
            for c in candidates:
                c["rerank_score"] = c.get("hybrid_score", 0.85)
                c["rerank_confidence_pct"] = round(c["rerank_score"] * 100, 1)
            return candidates[:top_k]

# Global tekil nesne
reranker = IndustrialReranker()

if __name__ == "__main__":
    print("Industrial FlashRank Reranker module ready.")
