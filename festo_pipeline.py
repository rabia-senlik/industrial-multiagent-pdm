"""
festo_pipeline.py
=================
Festo EGSL 2. Katman Anomali Olayı -> Metadata Filtreli RAG + FlashRank -> Qwen2.5 Token Streaming İş Emri
- Gerçek zamanlı kelime akışı (Token Streaming - st.write_stream uyumlu)
- Repeat penalty (1.18), Temperature (0.25), num_predict (550) ile sıfır döngüsel tekrar
- Hata tipine özel RAG sorguları:
  * KILAVUZ_RAY_KIRLENMESI -> 8074718g1.pdf Sayfa 14 (Temizlik & Bakım)
  * LOKAL_KASINTI_VE_EKSEN_KACIKLIGI -> 8074718g1.pdf Sayfa 8 (5.9 Nm Montaj)
  * BILYALI_SOMUN_VIDALI_MIL_ASINMASI -> 562226.pdf Sayfa 1 (50 µm Backlash)
  * TEST_KONTAK_YAY_BASKI_SAPMASI -> 562226.pdf Sayfa 2 (150 N Besleme Kuvveti)
"""

import json
import requests
from typing import Dict, Any, List, Generator
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchAny, MatchValue
from festo_rag_indexer import build_festo_kb
from reranker import reranker
from mcp_client import FestoMCPClient

FAULT_TO_RAG_QUERY = {
    # ---------------- 1. KATMAN (KIRMIZI ALARM - ACİL DURUŞ) ----------------
    "SURUCU_DONANIM_ARIZASI_VE_STO": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "SURUCU_DONANIM_ARIZASI_VE_STO Sürücü Hatası Aşırı Akım STO Tetiklendi E-Stop emniyet kablo kopukluğu PLC Reset"
    },
    "SERT_MEKANIK_SIKISMA_VE_CARPISMA": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "SERT_MEKANIK_SIKISMA_VE_CARPISMA Mekanik Çarpışma Aşırı Tork Takip Hatası Aşımı yabancı cisim parça kilitlenme Homing"
    },
    # ---------------- 2. KATMAN (SARI ALARM - KESTİRİMCİ BAKIM) ----------------
    "KILAVUZ_RAY_KIRLENMESI": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "KILAVUZ_RAY_KIRLENMESI Ray Kirlenmesi ve Yağlanma Arızası yumuşak bez LUB-KC1 gres LOTO emniyet tüy bırakmayan"
    },
    "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI Mekanik Kasıntı ve Cıvata Torku ZBH-7 merkezleme bileziği M5 cıvata 5.9 Nm sıkma torku"
    },
    "BOSLUK_ARTISI_VE_BACKLASH": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "BOSLUK_ARTISI_VE_BACKLASH Vidalı Mil Bilyalı Somun Aşınması pos_diff 40 um 50 um reversing backlash komparatör"
    },
    "BILYALI_SOMUN_VIDALI_MIL_ASINMASI": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "BOSLUK_ARTISI_VE_BACKLASH Vidalı Mil Bilyalı Somun Aşınması pos_diff 40 um 50 um reversing backlash komparatör"
    },
    "YAY_BASKI_SAPMASI": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "YAY_BASKI_SAPMASI Fikstür Test Baskı Yayı Gevşemesi contact hold torque 45.98 mm"
    },
    "TEST_KONTAK_YAY_BASKI_SAPMASI": {
        "docs": ["festo_egsl_istasyon5_sop.pdf"],
        "query": "YAY_BASKI_SAPMASI Fikstür Test Baskı Yayı Gevşemesi contact hold torque 45.98 mm"
    }
}

FAULT_THRESHOLDS = {
    "KILAVUZ_RAY_KIRLENMESI": "Kılavuzdaki %12.5 tork ve 3.0σ tespit eşiği aşılarak",
    "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI": "Kılavuzdaki 15.0 - 20.0 mm aralığında %11.0 lokal tork ve 4.0σ tespit eşiği aşılarak",
    "BOSLUK_ARTISI_VE_BACKLASH": "Kılavuzdaki 40.0 µm duruş takip hatası (backlash) uyarı eşiği aşılarak",
    "BILYALI_SOMUN_VIDALI_MIL_ASINMASI": "Kılavuzdaki 40.0 µm duruş takip hatası (backlash) uyarı eşiği aşılarak",
    "YAY_BASKI_SAPMASI": "Kılavuzdaki %3.0 - %9.5 üst temas torku tolerans sınırları aşılarak",
    "TEST_KONTAK_YAY_BASKI_SAPMASI": "Kılavuzdaki %3.0 - %9.5 üst temas torku tolerans sınırları aşılarak",
    "SURUCU_DONANIM_ARIZASI_VE_STO": "Sürücü donanım hata kodu (ErrorCode != 0) ve STO emniyet kesilmesi nedeniyle",
    "SERT_MEKANIK_SIKISMA_VE_CARPISMA": "Maksimum tork sınırı (%25.0) ve anlık takip hatası toleransı aşılarak",
}

SYSTEM_PROMPT = """Sen {station_name} ({station_id}) Otomasyon ve Bakım Başmühendisisin.
Görevin, sağlanan telemetri verisini ve Türkçe Standart Bakım Kılavuzunu (SOP) kullanarak operatör için resmi iş emri hazırlamaktır.

ÖNEMLİ BİÇİMLENDİRME KURALLARI:
1. "Oluşan Durum" satırında sağlanan Durum Özetini (kılavuz tespit eşiği, makine çalışma durumu, faz, ölçülen aktüel değer ve Z-Score) eksiksiz aktar.
2. "Olası Kök Neden" satırında kılavuzda yer alan "Olası Kök Neden:" açıklamasını 1 cümleyle yaz (Tespit kriteri veya başlıkları buraya alma).
3. "Uygulanacak Standart Bakım Adımları" başlığı altında her bir adımı MUTLAKA yeni bir satırda tire (- ) ile madde imi olarak yaz. Tüm adımlarda eksen adı olarak MUTLAKA "{station_name} ({station_id})" ifadesini kullan (Asla başka bir istasyon yazma!). Örnek:
- **Adım 1:** {station_name} ({station_id}) eksenini durdurun, sürücü enerjisini kesin ve LOTO emniyet kilidini uygulayın.
- **Adım 2:** Kılavuz ray yüzeyini ve bilyalı mili tüy bırakmayan yumuşak bir bez ile temizleyin.
4. "Referans Doküman" satırında doküman referansını belirt ve metni [SON] ile bitir.

FORMAT:
### {severity_badge} İŞ EMRİ: {station_id}

* **Oluşan Durum:** 
* **Olası Kök Neden:** 
* **Uygulanacak Standart Bakım Adımları:**
- **Adım 1:** ...
- **Adım 2:** ...

* **Referans Doküman:** 
[SON]"""

class FestoProductionPipeline:
    def __init__(self, model_name: str = "qwen2.5:3b"):
        self.model_name = model_name
        self.client, self.embedder = build_festo_kb()
        self.mcp_client = FestoMCPClient()
        self.last_mcp_trace = None
        
    def retrieve_context(self, event_json: Dict[str, Any]):
        diag = event_json["anomaly_diagnosis"]
        fault_code = diag["fault_code"]
        
        # Takma adları standart hata kodu ile eşle
        aliases = {
            "BILYALI_SOMUN_VIDALI_MIL_ASINMASI": "BOSLUK_ARTISI_VE_BACKLASH",
            "TEST_KONTAK_YAY_BASKI_SAPMASI": "YAY_BASKI_SAPMASI"
        }
        canonical_fault_code = aliases.get(fault_code, fault_code)

        # -------------------------------------------------------------
        # 1. MCP (Model Context Protocol 2.x) JSON-RPC 2.0 İle Araç Çağrısı
        # -------------------------------------------------------------
        mcp_call = self.mcp_client.call_tool("search_festo_sop", {"fault_code": canonical_fault_code})
        self.last_mcp_trace = mcp_call

        try:
            structured = mcp_call["response"]["result"]["structured_data"]
            if structured.get("status") == "SUCCESS":
                return [{
                    "id": 1,
                    "title": f"{structured.get('source')} - Sayfa {structured.get('page')}",
                    "text": structured.get("text", ""),
                    "source": structured.get("source"),
                    "page": structured.get("page"),
                    "score": 1.0,
                    "mcp_routed": True
                }]
        except Exception:
            pass
        
        # Fallback (Doğrudan Qdrant sorgusu)
        rag_config = FAULT_TO_RAG_QUERY.get(canonical_fault_code, {
            "docs": ["festo_egsl_istasyon5_sop.pdf"],
            "query": f"Festo EGSL {canonical_fault_code} maintenance"
        })
        
        target_docs = rag_config["docs"]
        query = rag_config["query"]
        query_vec = self.embedder.embed([query])[0]
        
        hits = self.client.query_points(
            collection_name="festo_egsl_docs",
            query=query_vec,
            query_filter=Filter(must=[FieldCondition(key="fault_code", match=MatchValue(value=canonical_fault_code))]),
            limit=1
        ).points
        
        if not hits:
            doc_filter = Filter(
                must=[FieldCondition(key="source", match=MatchAny(any=target_docs))]
            )
            hits = self.client.query_points(
                collection_name="festo_egsl_docs",
                query=query_vec,
                query_filter=doc_filter,
                limit=3
            ).points
        
        candidates = [{
            "id": h.id,
            "title": f"{h.payload.get('source')} - Sayfa {h.payload.get('page')}",
            "text": h.payload.get("text", ""),
            "source": h.payload.get("source"),
            "page": h.payload.get("page"),
            "score": float(h.score)
        } for h in hits]
        
        return candidates[:1]

    def build_user_prompt(self, event_json: Dict[str, Any], top_chunks: list) -> str:
        station = event_json["station"]
        diag = event_json["anomaly_diagnosis"]
        
        metric = str(diag.get("metric", "act_torque_pct"))
        if "torque" in metric:
            unit_str = "% (Tork Yüzdesi)"
        elif "diff" in metric or "pos" in metric:
            unit_str = "µm (Takip Hatası/Boşluk)"
        elif "error" in metric:
            unit_str = "Hata Kodu"
        else:
            unit_str = ""

        severity = str(event_json.get("severity", "WARNING_LAYER_2"))
        is_layer_1 = "1" in severity or "CRIT" in severity or "ERROR" in severity
        fault_code = diag.get("fault_code", "")
        threshold_info = FAULT_THRESHOLDS.get(fault_code, "Kılavuzdaki anomali tespit kriteri aşılarak")

        if is_layer_1:
            durum_aciklamasi = f"Makine donanım hatasına geçti ve DURDURULDU. {threshold_info}, {diag['phase']} fazında, {diag.get('position_range_mm', 'Tüm Strok')} konumunda ölçülen değer: {diag['observed_mean']} {unit_str}."
        else:
            durum_aciklamasi = f"Makine şu an üretimde ÇALIŞMAYA DEVAM EDİYOR (Kestirimci Bakım Uyarısı). {threshold_info}, {diag['phase']} fazında, {diag.get('position_range_mm', 'Tüm Strok')} konumunda aktüel ölçülen değer: {diag['observed_mean']} {unit_str} (Normal Referans: {diag['baseline_mean']} {unit_str}, Z-Score Sapması: {diag['z_score']}σ)."

        clean_chunks = []
        for c in top_chunks:
            txt = c.get("text", "").replace("•", "\n- ")
            clean_chunks.append(txt)
        chunks_text = "\n".join(clean_chunks)
        
        return f"""İstasyon: {station['name']} ({station['hardware_model']})
Durum Özeti: {durum_aciklamasi}
Teşhis Edilen Arıza: {diag['fault_code']}

Resmi Kılavuz (SOP):
{chunks_text}
"""

    def stream_process_anomaly_event(self, event_json: Dict[str, Any]) -> Generator[str, None, None]:
        top_chunks = self.retrieve_context(event_json)
        user_prompt = self.build_user_prompt(event_json, top_chunks)
        station_id = event_json.get("station", {}).get("id", "IST-5")
        station_name = event_json.get("station", {}).get("name", f"İstasyon {station_id}")
        severity = str(event_json.get("severity", "WARNING_LAYER_2"))
        severity_badge = "🔴 1. KATMAN ACİL DURUŞ" if ("1" in severity or "CRIT" in severity or "ERROR" in severity) else "🟡 2. KATMAN ERKEN UYARI"

        formatted_system_prompt = SYSTEM_PROMPT.format(
            station_id=station_id,
            station_name=station_name,
            severity_badge=severity_badge
        )

        payload = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": formatted_system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "stream": True,
            "keep_alive": -1,
            "options": {
                "num_gpu": 99,
                "num_ctx": 2048,
                "temperature": 0.10,
                "repeat_penalty": 1.20,
                "num_predict": 750,
                "stop": ["[SON]", "<|im_end|>"]
            }
        }

        try:
            resp = requests.post("http://localhost:11434/api/chat", json=payload, stream=True, timeout=30)
            for line in resp.iter_lines():
                if line:
                    data = json.loads(line)
                    token = data.get("message", {}).get("content", "")
                    if token:
                        yield token
        except Exception as e:
            yield f"\n⚠️ LLM Bağlantı Hatası: {e}"

    def process_anomaly_event_sync(self, event_json: Dict[str, Any]) -> Dict[str, Any]:
        top_chunks = self.retrieve_context(event_json)
        tokens = list(self.stream_process_anomaly_event(event_json))
        return {
            "event_id": event_json.get("event_id"),
            "work_order": "".join(tokens),
            "matched_sources": [f"{c.get('source')} (Sayfa {c.get('page')})" for c in top_chunks]
        }
