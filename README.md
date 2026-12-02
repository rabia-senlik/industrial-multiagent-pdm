# ⚡ industrial-multiagent-pdm

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Protocol](https://img.shields.io/badge/PLC-Beckhoff%20TwinCAT%203%20ADS-orange)
![Streaming](https://img.shields.io/badge/Streaming-Redis%20Streams-red?logo=redis&logoColor=white)
![VectorDB](https://img.shields.io/badge/RAG-Qdrant%20%2B%20FlashRank-purple)
![MCP](https://img.shields.io/badge/Protocol-MCP%202.x%20(JSON--RPC%202.0)-green)
![LLM](https://img.shields.io/badge/LLM-Ollama%20Qwen2.5%20(On--Premise)-black)

**Endüstri 4.0 / Kestirimci Bakım (Predictive Maintenance) ve Otonom İş Emri Üretim Platformu.**

Bu proje; **Beckhoff TwinCAT 3 PLC** üzerinden **%100 salt-okunur (Read-Only)** ADS protokolüyle yüksek frekanslı eksen telemetrisi toplayan, **Redis Streams** ile veriyi işleyen, **2 Katmanlı Hibrit Anomali Tespiti (Katı Donanım Limitleri + 4-Fazlı Z-Score)** ile erken aşınmaları yakalayan ve **Model Context Protocol (MCP) + Grounded RAG (Qdrant & FlashRank)** üzerinden **Ollama (Qwen 2.5)** ile operatöre canlı (token streaming) bakım iş emri üreten uçtan uca bir endüstriyel yapay zeka sistemidir.

---

## 🧭 Sistem Mimarisi (Uçtan Uca Veri Akışı)

```mermaid
flowchart LR
    PLC["Beckhoff TwinCAT 3 PLC<br/>(ADS Read-Only · 8 İstasyon + Döner Tabla)"] -->|"pyads · ActPos, ActVelo,<br/>PosDiff, ActTorque, ErrorCode, StateDWord"| GW["plc_gateway.py<br/>(OT Gateway & HTTP API :8506)"]
    GW -->|"XADD (maxlen=10000)"| REDIS[("Redis Streams<br/>factory:ist<N>:stream")]
    REDIS -->|"80-100 Satır Çevrim Buffer"| DET["Hibrit Anomali Motoru<br/>(1. Katman Limit + 2. Katman 4-Fazlı Z-Score)"]
    DET -->|"Ardışık 3 Çevrim Onayı"| PIPE["festo_pipeline.py<br/>(MCP Client + Prompt Guardrails)"]
    PIPE <-->|"JSON-RPC 2.0"| MCP["festo_mcp_server.py<br/>(MCP 2.x Server)"]
    MCP --> QDRANT[("Qdrant Vektör DB + FlashRank<br/>Onaylı SOP & Festo Katalogları")]
    PIPE -->|"stream=True · temp=0.10"| LLM["Ollama (Qwen 2.5 3B)<br/>%100 On-Premise"]
    LLM -->|"Token Streaming"| UI["Streamlit Kokpiti (app.py)<br/>Canlı Andon & İş Emri Ekranı"]
```

---

## 🔌 Model Context Protocol (MCP 2.x) Mimarisi

Proje, LLM'in saha verilerine ve kurumsal bakım kaynaklarına doğrudan veya kontrolsüz erişmesi yerine standart **Anthropic MCP 2.x (Host – Client – Server)** katmanlı yapısını kullanır.

<p align="center">
  <img src="./mcp_architecture_vertical.png" alt="Model Context Protocol (MCP) Workflow" width="760" />
</p>

### MCP Araç Katmanı (`festo_mcp_server.py` & `mcp_client.py`)

İstekler `FestoMCPClient` üzerinden **JSON-RPC 2.0 (`tools/call`)** formatında `Festo-Station5-Industrial-Server` sunucusuna iletilir ve canlı izleri Streamlit arayüzünde görüntülenir:

| MCP Aracı (`tool_name`) | Görevi | Bağlı Kaynak |
| :--- | :--- | :--- |
| `search_festo_sop` | Arıza koduna (`fault_code`) göre metadata filtreli Qdrant SOP araması yapar. | Qdrant Vector DB (`festo_egsl_docs`) |
| `get_live_plc_telemetry` | Beckhoff PLC çevrimiçiyse canlı ADS telemetrisi okur, değilse yerel referans önbelleğini döner. | Beckhoff TwinCAT ADS / Edge Cache |
| `calculate_z_score` | Ölçülen aktüel değeri altın referans (`BASELINE_STATS`) ile kıyaslayıp $Z$-skorunu hesaplar. | İstatistiksel Referans Motoru |
| `dispatch_erp_work_order` | Üretilen arıza ve bakım iş emrini SAP PM / Maximo formatında (`WO-...`) kaydeder. | ERP / Bakım Bildirim Katmanı |

---

## 🛡️ 2 Katmanlı Hibrit Anomali Tespiti & Feature Engineering

Sadece yapay zekaya veya sadece sabit eşiklere güvenmek yerine **reaktif donanım güvenliği** ile **proaktif kestirimci bakım** birleştirilmiştir:

### 🔴 1. Katman: Reaktif Donanım Güvenliği (0 ms Deterministik Limitler)
- **`SURUCU_DONANIM_ARIZASI_VE_STO`**: Sürücü donanım hata kodu (`ErrorCode != 0`) veya STO emniyet kesilmesi.
- **`SERT_MEKANIK_SIKISMA_VE_CARPISMA`**: Maksimum tork aşımı veya sert mekanik kilitlenme (`act_torque_pct` / `0.205 Nm` katalog sınırı).

### 🟡 2. Katman: Proaktif Kestirimci Bakım (4-Fazlı Z-Score & Uzamsal Analiz)
Ham PLC verisi doğrudan $Z = \frac{x - \mu}{\sigma}$ formülüne verilmez; önce **öznitelik çıkarımı (feature engineering)** ve **80–100 satırlık çevrim pencerelemesi** uygulanır:

1. **Bitwise Durum Ayrımı (`StateDWord`):** `b_moving` biti ve hız eşiğiyle hareket/duruş anları ayrıştırılır.
2. **Seyir Fazı İzolasyonu (`UP_CRUISE` / `DOWN_CRUISE`):** $|v| > 85\text{ mm/s}$ filtresiyle kalkış ataleti ($F = m \cdot a$) dışlanır, yerçekimi yönüne göre yukarı ($+7.56\%$) ve aşağı ($-5.35\%$) torkları ayrı havuzlarda incelenir (`KILAVUZ_RAY_KIRLENMESI`).
3. **Uzamsal Strok Segmentasyonu (`STROKE_MAP`):** Strok 5 mm'lik pencerelere bölünerek yalnızca belirli bir bölgedeki (ör. `15–20 mm`) montaj/cıvata kaynaklı lokal kasıntılar tespit edilir (`LOKAL_KASINTI_VE_EKSEN_KACIKLIGI`).
4. **Duruş Oturma Boşluğu (`SETTLED_BACKLASH`):** Hareket halindeki dinamik PI gecikmesi yerine `b_moving == False` iken son 5 örneğin ortalaması (`tail(5).mean()`) alınarak saf vidalı mil boşluğu ölçülür (`40 µm` erken uyarı, `50 µm` Festo `562226.pdf` katalog sınırı).
5. **Üst Kontak Baskı Torku (`TOP_HOLD`):** `act_pos_mm > 45.0` ve `b_moving == False` iken tutma torku ($+5.80\%$) izlenerek test fikstürü yay kırılması/erimesi ayrıştırılır (`YAY_BASKI_SAPMASI`).
6. **Yalancı Alarm Koruması (`redis_station5_consumer.py`):** Geçici voltaj/mekanik gürültüleri elemek için $Z > 3.0\sigma$ sapmasının **ardışık 3 tam iş çevrimi** sürmesi şartı aranır.

---

## 🧠 Halüsinasyon Sıfırlama (Grounded RAG)

Küçük yerel modellerin (Qwen 2.5 3B) teknik kılavuz dışı tavsiyeler üretmesini engellemek için çok katmanlı koruma uygulanır:
- **Yapısal SOP İndeksleme (`festo_rag_indexer.py` & `build_festo_sop_pdf.py`):** Onaylı Türkçe bakım prosedürü (`festo_egsl_istasyon5_sop.pdf`) `HATA MODU` bazında bölünüp metadata (`fault_code`, `section`, `page`) ile Qdrant'a indekslenir.
- **Kanonik Arıza Eşleme & Metadata Filtresi:** `FAULT_TO_RAG_QUERY` ve Qdrant `FieldCondition` filtreleri alakasız dokümanların bağlama girmesini engeller.
- **Yerel Cross-Encoder Reranker (`reranker.py`):** `ms-marco-TinyBERT-L-2-v2` (FlashRank) ile aday pasajlar CPU üzerinde milisaniyeler içinde yeniden sıralanır.
- **Deterministik Çıkarım:** Ollama `/api/chat` çağrısında `temperature=0.10`, `repeat_penalty=1.20` ve `[SON]` durdurma belirteci ile yalnızca kanıtlı bakım adımları token streaming olarak ekrana basılır.

---

## 📊 İzlenen Hat ve İstasyonlar

`plc_gateway.py` tek bir döngüde 8 test istasyonunu ve döner tablayı salt-okunur olarak izler, Redis Streams'e (`factory:ist<N>:stream`) ve Andon özetine (`factory:live_stations_summary`) yazar:

- **İstasyon 3:** `AXES.Ist3DirencOlcum` (Direnç Ölçüm)
- **İstasyon 4:** `AXES.Ist4ACYukGe` (AC Yük Geçiş)
- **İstasyon 5:** `AXES.Ist5DCYukGe` (DC Yük Geçiş — Festo EGSL-BS-45-200-3P Altın Referans)
- **İstasyon 6:** `AXES.Ist6KonOlcum` (Kontak Ölçüm)
- **İstasyon 7:** `AXES.Ist7KonDayTest` (Kontak Dayanım Test)
- **İstasyon 8:** `AXES.Ist8StdFonkTest` (Standart Fonksiyon Test)
- **İstasyon 9:** `AXES.Ist9MiniFonkTest` (Mini Fonksiyon Test)
- **İstasyon 11:** `AXES.Ist11EnerjiOlcum` (Enerji Ölçüm)
- **Döner Tabla:** `AXES.DonerTabla` (Hat döngü durumu takibi)

---

## 📁 Proje Dosya Yapısı

| Dosya | Açıklama |
| :--- | :--- |
| `app.py` | 2 sekmeli Streamlit kokpiti: 8-İstasyon Canlı Andon Paneli (250 ms HTTP polling), Anomali Enjeksiyonu, Token Streaming İş Emri, MCP JSON-RPC İzi ve Canlı Eksen Grafikleri. |
| `plc_gateway.py` | Beckhoff TwinCAT 3 ADS ➔ Redis Streams ağ geçidi ve port `8506` CORS destekli canlı telemetri JSON API sunucusu. |
| `festo_station5_detector.py` | Kalibre edilmiş saha referanslarıyla çalışan 4-fazlı Z-Score ve strok dilimleme anomali dedektörü. |
| `redis_station5_consumer.py` | Redis Stream okuyucu, 80-satırlık çevrim tamponu ve ardışık 3 çevrim onay mekanizması. |
| `festo_pipeline.py` | MCP istemci yönlendirmeli RAG bağlam çekme ve Ollama Qwen 2.5 token streaming iş emri üreticisi. |
| `festo_mcp_server.py` & `mcp_client.py` | Anthropic MCP 2.x sunucusu ve JSON-RPC 2.0 istemci köprüsü. |
| `festo_rag_indexer.py` & `reranker.py` | Qdrant In-Memory vektör indeksleme ve FlashRank (`ms-marco-TinyBERT-L-2-v2`) reranker modülü. |
| `build_festo_sop_pdf.py` | İstasyon 5 standart Türkçe bakım SOP PDF doküman üreticisi. |
| `read_station5_live.py`, `record_station5_baseline.py`, `scan_plc_axes.py` | PLC canlı okuma, 20 Hz referans CSV toplama ve TwinCAT sembol tarama araçları. |
| `istasyon5_referans.csv` & `ist5_baseline.json` | Sahadan toplanan sağlıklı referans telemetri veri seti ve kalibre edilmiş faz istatistikleri. |
| `docs/festo_egsl/` | Festo EGSL resmi teknik dokümanları (`562226.pdf`, `8074718g1.pdf`, `202983_documentation.pdf`) ve üretilmiş SOP kılavuzu. |

---

## ⚙️ Kurulum ve Çalıştırma

### 1. Ortam Değişkenlerini Ayarlayın
Hassas ağ ve servis bilgileri kod içinde tutulmaz; `.env` üzerinden yüklenir:
```bash
cp .env.example .env
```
`.env` dosyasını kendi ortamınıza göre doldurun:
```dotenv
PLC_IP=192.168.x.x
PLC_AMS_NET_ID=192.168.x.x.1.1
PLC_PORT=851

REDIS_HOST=localhost
REDIS_PORT=6379

# Opsiyonel LLMOps
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://us.cloud.langfuse.com
```

### 2. Servisleri Başlatın
1. **Redis** (`localhost:6379`) ve **Ollama** (`qwen2.5:3b` modeli) servislerinin çalıştığından emin olun:
   ```bash
   ollama pull qwen2.5:3b
   ```
2. **PLC Ağ Geçidini (Gateway)** başlatın (opsiyonel — PLC bağlı değilken kokpit test/simülasyon modunda çalışmaya devam eder):
   ```bash
   python plc_gateway.py
   ```
3. **Streamlit Karar Kokpitini** başlatın:
   ```bash
   streamlit run app.py
   ```
