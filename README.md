# industrial-multiagent-pdm

Endüstriyel kestirimci bakım (Predictive Maintenance) için **Beckhoff TwinCAT 3 ADS**, **Redis Streams**, **2 Katmanlı Hibrit Anomali Tespiti (Hard Limits + 4-Fazlı Z-Score)**, **Qdrant + FlashRank Grounded RAG**, **MCP (Model Context Protocol)** ve **Ollama (Qwen 2.5)** tabanlı çok istasyonlu izleme ve bakım iş emri üretim platformu.

## Mimari Akış

```text
Beckhoff TwinCAT 3 PLC (ADS, Read-Only)
   └─▶ Redis Streams (factory:ist<N>:stream)
          └─▶ Hibrit Anomali Motoru (Katalog Limitleri + Faz Bazlı Z-Score)
                 └─▶ Qdrant Vektör DB + FlashRank Cross-Encoder Reranker
                        └─▶ Ollama (Qwen 2.5) Token Streaming İş Emri + MCP
                               └─▶ Streamlit Karar Kokpiti
```

## Öne Çıkan Bileşenler

- **OT Veri Toplama (`plc_gateway.py`, `read_station5_live.py`, `scan_plc_axes.py`):** Beckhoff TwinCAT ADS protokolü üzerinden salt-okunur (read-only) eksen telemetrisi (`ActPos`, `ActVelo`, `PosDiff`, `ActTorque`, `ErrorCode`, `StateDWord`) okuyarak Redis Streams'e aktarır.
- **4-Fazlı ve Uzamsal Anomali Tespiti (`festo_station5_detector.py`, `redis_station5_consumer.py`):**
  - Yukarı/aşağı seyir fazlarını (`|act_velo_mm_s| > 85`) ayırarak ivmelenme ataletini dışlar.
  - 5 mm'lik strok dilimleri (`STROKE_MAP`) ile lokal kasıntı ve eksen kaçıklığını izler.
  - Duruş anındaki yerleşmiş takip hatası (`settled_backlash`) ile vidalı mil aşınmasını (`40 µm` uyarı / `50 µm` katalog sınırı) tespit eder.
  - Tepe kontak tutma torku (`TOP_HOLD`) ile fikstür/yay baskı sapmalarını ayrıştırır.
- **Halüsinasyon Önleyici Grounded RAG (`festo_rag_indexer.py`, `reranker.py`, `festo_pipeline.py`):** Qdrant metadata filtresi + `ms-marco-TinyBERT-L-2-v2` (FlashRank) yeniden sıralama ve arıza koduna özel sorgu eşleştirmesi ile resmi SOP/katalog sayfalarına dayalı iş emri üretir.
- **Model Context Protocol (`festo_mcp_server.py`, `mcp_client.py`):** `search_festo_sop`, `get_live_plc_telemetry`, `calculate_z_score` ve `dispatch_erp_work_order` araçlarını JSON-RPC 2.0 arayüzüyle sunar.
- **Kokpit Arayüzü (`app.py`):** Canlı anomali enjeksiyonu, token streaming iş emri çıktısı ve Redis Stream telemetri grafikleri.

## Kurulum ve Yapılandırma

1. Ortam değişkenlerini oluşturun:
   ```bash
   cp .env.example .env
   ```
2. `.env` dosyasını kendi ağ ve servis bilgilerinizle güncelleyin:
   - `PLC_IP`, `PLC_AMS_NET_ID`, `PLC_PORT`
   - `REDIS_HOST`, `REDIS_PORT`
   - `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` (opsiyonel)
3. Gerekli servislerin (Redis, Ollama `qwen2.5:3b`) çalıştığından emin olduktan sonra arayüzü başlatın:
   ```bash
   streamlit run app.py
   ```
