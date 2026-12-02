"""
festo_rag_indexer.py
====================
Festo EGSL PDF Dokümanlarını Sayfa Bazında Metadata ile Qdrant'a İndeksleme
Dokümanlar:
- docs/festo_egsl/562226.pdf (Teknik Veri Sayfası)
- docs/festo_egsl/8074718g1.pdf (Kullanma & Montaj Kılavuzu)
- docs/festo_egsl/202983_documentation.pdf (Seri Kataloğu & Moment Limitleri)

Metadata:
- source: pdf dosya adı
- page: sayfa numarası (1-based)
- section: ana bölüm başlığı
"""
from pathlib import Path
import pypdf
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, VectorParams, Distance, Filter, FieldCondition, MatchValue

class RobustEmbedder:
    def __init__(self, dim: int = 128):
        self.dim = dim

    def embed(self, texts: list) -> list:
        vectors = []
        for text in texts:
            vec = np.zeros(self.dim, dtype=np.float32)
            words = text.lower().replace("\n", " ").split()
            for w in words:
                idx = hash(w) % self.dim
                vec[idx] += 1.0
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            vectors.append(vec.tolist())
        return vectors

DOCS_DIR = Path(__file__).parent / "docs" / "festo_egsl"

def extract_and_chunk_pdfs():
    chunks = []
    chunk_id = 1
    
    # Sadece İstasyon 5 onaylı Türkçe SOP kılavuzunu indeksle
    pdf_files = [
        ("festo_egsl_istasyon5_sop.pdf", "İstasyon 5 Standart Bakım ve Arıza SOP Kılavuzu")
    ]
    
    for filename, doc_title in pdf_files:
        pdf_path = DOCS_DIR / filename
        if not pdf_path.exists():
            print(f"⚠️ Dosya bulunamadı: {pdf_path}")
            continue
            
        reader = pypdf.PdfReader(str(pdf_path))
        print(f"📄 Okunuyor: {filename} ({len(reader.pages)} sayfa)...")
        
        full_text = "\n".join([p.extract_text() for p in reader.pages])
        sections = full_text.split("HATA MODU:")
        
        # İlk kısım genel bilgiler
        chunks.append({
            "id": chunk_id,
            "text": sections[0].strip(),
            "metadata": {
                "source": filename,
                "doc_title": doc_title,
                "page": 1,
                "section": "GENEL_BILGILER"
            }
        })
        chunk_id += 1
        
        fault_codes = [
            "SURUCU_DONANIM_ARIZASI_VE_STO",
            "SERT_MEKANIK_SIKISMA_VE_CARPISMA",
            "KILAVUZ_RAY_KIRLENMESI",
            "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI",
            "BOSLUK_ARTISI_VE_BACKLASH",
            "YAY_BASKI_SAPMASI"
        ]
        
        for sec_idx, sec in enumerate(sections[1:], 1):
            clean_sec_text = ("HATA MODU: " + sec).strip()
            f_code = fault_codes[sec_idx - 1] if sec_idx <= len(fault_codes) else "UNKNOWN"
            chunks.append({
                "id": chunk_id,
                "text": clean_sec_text,
                "metadata": {
                    "source": filename,
                    "doc_title": doc_title,
                    "page": 1 if sec_idx <= 2 else (2 if sec_idx <= 4 else 3),
                    "section": f"HATA_MODU_{sec_idx}",
                    "fault_code": f_code
                }
            })
            chunk_id += 1
            
    print(f"✅ Toplam {len(chunks)} adet standart SOP bölümü indekslendi.")
    return chunks

def build_festo_kb():
    client = QdrantClient(":memory:")
    embedder = RobustEmbedder(dim=128)
    collection_name = "festo_egsl_docs"
    
    client.create_collection(
        collection_name=collection_name,
        vectors_config=VectorParams(size=128, distance=Distance.COSINE)
    )
    
    chunks = extract_and_chunk_pdfs()
    texts = [c["text"] for c in chunks]
    vectors = embedder.embed(texts)
    
    points = [
        PointStruct(
            id=c["id"],
            vector=vec,
            payload={
                **c["metadata"],
                "text": c["text"]
            }
        ) for c, vec in zip(chunks, vectors)
    ]
    
    client.upsert(collection_name=collection_name, points=points)
    print(f"🚀 Qdrant koleksiyonu '{collection_name}' hazır! ({len(points)} vektör indekslendi).")
    return client, embedder

if __name__ == "__main__":
    client, embedder = build_festo_kb()
