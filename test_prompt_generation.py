import requests
import json

SYSTEM_PROMPT = """Sen Festo Kestirimci Bakım Başmühendisisin. Görevin, gelen telemetri verisine ve teknik dokümana dayanarak saha teknisyeni için net bir iş emri hazırlamaktır.

KESİN KURALLAR:
1. Girdideki cümleleri ASLA papağan gibi kopyalama. Her başlıkta farklı ve yeni bir bilgi ver.
2. Aşağıdaki şablonu harfiyen doldur:

### 🟡 ERKEN UYARI İŞ EMRİ: {station_id}
* **Tespit Edilen Anomali:** (Sinyal sapmasını ve etkilenen pozisyonu/yönü 1 cümleyle açıkla)
* **Olası Kök Neden:** (Bunun fiziksel/mekanik sebebini 1 cümleyle belirt: toz, çapak, kasıntı, boşluk vb.)
* **Uygulanacak Bakım Adımları:** (Dokümandaki temizlik, 5.9 Nm sıkma torku veya kontrol adımlarını 1-2-3 şeklinde emir kipiyle yaz)
* **Referans Doküman:** (Kullanılan PDF dosyası ve sayfa numarası)

TERİM SÖZLÜĞÜ:
- Tightening torque -> Sıkma torku (5.9 Nm)
- Soft cloth -> Yumuşak bez
- Gentle detergent -> Aşındırıcı olmayan hafif deterjan
- Lubricated for life -> Ömür boyu yağlamalı
- Centring sleeve -> Merkezleme manşonu"""

user_prompt_cleaning = """İstasyon: İstasyon 5 (Festo EGSL-BS-45-200-3P)
Arıza Kodu: KILAVUZ_RAY_KIRLENMESI
Telemetri: Yukarı seyir fazında tork %7.56 referansından %14.20 seviyesine yükseldi (Z-Score: 4.02, 3 çevrimdir sürüyor).

Doküman Bilgisi (8074718g1.pdf - Sayfa 14):
8 Service and maintenance
Switch off the controller before any work on the EGSL and secure the controller to prevent it from being switched on again.
On cleaning and maintenance:
If necessary, clean the EGSL with a soft cloth. Cleaning agents: Any gentle detergent.
Recommendation: Send the product to our repair service.
562226.pdf Sayfa 2: Bakım aralığı: Ömür boyu yağlama. Boşta çalışma tahrik torku: 0.09 Nm."""

payload = {
    "model": "qwen2.5:3b",
    "messages": [
        {"role": "system", "content": SYSTEM_PROMPT.format(station_id="IST-5")},
        {"role": "user", "content": user_prompt_cleaning}
    ],
    "stream": False,
    "options": {
        "temperature": 0.25,
        "repeat_penalty": 1.18,
        "num_predict": 550
    }
}

resp = requests.post("http://localhost:11434/api/chat", json=payload).json()
print("=== ÜRETİLEN İŞ EMRİ ===")
print(resp["message"]["content"])
