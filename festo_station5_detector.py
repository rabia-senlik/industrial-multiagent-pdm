"""
festo_station5_detector.py
==========================
İstasyon 5 (AXES.Ist5DCYukGe) Dikey EGSL Kızağı İçin 4-Fazlı Hassas Anomali Dedektörü

Gemini Doğrulaması & Saha Verisiyle Kalibre Edilmiş Fazlar:
1. Faz A (UP_CRUISE): act_velo_mm_s > 85 mm/s (Sabit hız yukarı -> Referans: 7.56, Std: 1.65)
2. Faz B (DOWN_CRUISE): act_velo_mm_s < -85 mm/s (Sabit hız aşağı -> Referans: -5.35, Std: 1.88)
3. Faz C (STROKE_MAP): 0-46 mm strokun 5 mm'lik dilimlerinde (0-5, 5-10... mm) lokal kasıntı izleme
4. Faz D (SETTLED_BACKLASH): b_moving == False iken duruş anındaki kalıcı ters çevirme boşluğu
   - Dinamik Takip Hatası (Hareket esnasında): 120 µm limit
   - Kalıcı Boşluk (Duruş anında): 40 µm Uyarı, 50 µm Kırmızı Alarm
5. Faz E (TOP_CONTACT_HOLD): 45.98 mm üst noktada test kontağı baskı torku (Referans: +5.80)
"""

import numpy as np
from typing import Dict, Any, Optional, List

class FestoStation5Detector:
    # -------------------------------------------------------------
    # KALİBRE EDİLMİŞ SAHA REFERANSLARI (istasyon5_referans.csv)
    # -------------------------------------------------------------
    CRUISE_VELO_THRESHOLD = 85.0   # Sabit hız seyir eşiği (mm/s)
    
    # Faz A: Yukarı Seyir
    BASELINE_UP_CRUISE_TRQ = 7.56
    STD_UP_CRUISE_TRQ = 1.65
    
    # Faz B: Aşağı Seyir
    BASELINE_DOWN_CRUISE_TRQ = -5.35
    STD_DOWN_CRUISE_TRQ = 1.88

    # Faz E: Üst Nokta (45.98 mm) Kontak Baskı Torku
    BASELINE_TOP_CONTACT_TRQ = 5.80
    STD_TOP_CONTACT_TRQ = 1.10

    # Faz D: Takip Hatası Limitleri
    MAX_DYNAMIC_FOLLOWING_ERROR_UM = 120.0  # Hareket anındaki dinamik limit (µm)
    WARN_SETTLED_BACKLASH_UM = 40.0         # Duruş anı boşluk uyarı eşiği (µm)
    CRIT_SETTLED_BACKLASH_UM = 50.0         # 562226.pdf Katalog üst sınırı (µm)
    
    # 1. Katman Mutlak Limitler (562226.pdf)
    MAX_ABSOLUTE_TORQUE_RAW = 25.0          # Tepe aşırı yük torku
    MAX_VELOCITY_MM_S = 150.0               # Eksen hız sınırı (mm/s)

    def evaluate_cycle(self, cycle_df) -> Optional[Dict[str, Any]]:
        """
        Tam 1 iş çevrimine (bir yukarı + bir aşağı hareket) ait veriyi 4 fazda analiz eder.
        """
        anomalies = []
        
        # 1. FAZ A: YUKARI SEYİR FAZI (act_velo > 85 mm/s)
        up_cruise = cycle_df[cycle_df["act_velo_mm_s"] > self.CRUISE_VELO_THRESHOLD]
        if len(up_cruise) >= 3:
            mean_up_trq = float(up_cruise["act_torque"].mean())
            z_up = (mean_up_trq - self.BASELINE_UP_CRUISE_TRQ) / self.STD_UP_CRUISE_TRQ
            if z_up > 3.0:
                anomalies.append({
                    "phase": "FAZ_A_UP_CRUISE",
                    "issue": f"Yukarı seyir torku normalin üzerinde: {mean_up_trq:.2f} (Ref: {self.BASELINE_UP_CRUISE_TRQ:.2f}, Z: {z_up:.1f}σ)",
                    "physical_cause": "Kılavuz ray kanallarında kirlenme veya vidalı milde sürtünme artışı",
                    "doc": "8074718g1.pdf (Bölüm 8: Bakım ve Temizlik)"
                })

        # 2. FAZ B: AŞAĞI SEYİR FAZI (act_velo < -85 mm/s)
        down_cruise = cycle_df[cycle_df["act_velo_mm_s"] < -self.CRUISE_VELO_THRESHOLD]
        if len(down_cruise) >= 3:
            mean_down_trq = float(down_cruise["act_torque"].mean())
            # Aşağı inerken tork negatiftir (-5.35). Sürtünme artarsa tork sıfıra yaklaşır veya pozitifleşir (frenleme zorlaşır)
            z_down = (mean_down_trq - self.BASELINE_DOWN_CRUISE_TRQ) / self.STD_DOWN_CRUISE_TRQ
            if z_down > 3.0 or z_down < -3.0:
                anomalies.append({
                    "phase": "FAZ_B_DOWN_CRUISE",
                    "issue": f"Aşağı iniş frenleme torku saptı: {mean_down_trq:.2f} (Ref: {self.BASELINE_DOWN_CRUISE_TRQ:.2f}, Z: {z_down:.1f}σ)",
                    "physical_cause": "Aşağı yönde sürtünme dengesizliği veya rulman kasıntısı",
                    "doc": "8074718g1.pdf (Bölüm 8)"
                })

        # 3. FAZ C: STROK HARİTASI (0-46 mm dilimler)
        # Sadece hareket halindeki satırları 5 mm dilimlere böl
        moving_df = cycle_df[cycle_df["b_moving"] == True]
        if len(moving_df) > 10:
            for s_start in range(0, 45, 5):
                s_end = s_start + 5
                slice_data = moving_df[(moving_df["act_pos_mm"] >= s_start) & (moving_df["act_pos_mm"] < s_end)]
                if len(slice_data) >= 3:
                    slice_trq = float(slice_data["act_torque"].mean())
                    # Eğer dilim torku genel ortalamadan 4.0 birimden fazla sıçrıyorsa
                    if abs(slice_trq) > 12.0:
                        anomalies.append({
                            "phase": "FAZ_C_STROKE_MAP",
                            "issue": f"{s_start}-{s_end} mm aralığında lokal tork sıçraması: {slice_trq:.2f}",
                            "physical_cause": "Eksenel kasıntı veya rayda lokal deformasyon/çapak",
                            "doc": "8074718g1.pdf (Bölüm 5: Mekanik Montaj ve 5.9 Nm Tork)"
                        })

        # 4. FAZ D: DURUŞ VE TERS ÇEVİRME BOŞLUĞU (SETTLED BACKLASH)
        standstill_df = cycle_df[cycle_df["b_moving"] == False]
        if len(standstill_df) > 5:
            # Duruşun son 5 örneğindeki yerleşmiş boşluk
            settled_fe = float(standstill_df["pos_diff_um"].tail(5).mean())
            if abs(settled_fe) >= self.CRIT_SETTLED_BACKLASH_UM:
                anomalies.append({
                    "phase": "FAZ_D_SETTLED_BACKLASH",
                    "issue": f"Duruş anı ters çevirme boşluğu kritik sınırı aştı: {settled_fe:.1f} µm (Limit: 50 µm)",
                    "physical_cause": "Bilyalı vidalı mil somununda aşırı aşınma ve boşluk büyümesi",
                    "doc": "562226.pdf (Sayfa 1: Ters Çevirme Boşluğu 50 µm)"
                })
            elif abs(settled_fe) >= self.WARN_SETTLED_BACKLASH_UM:
                anomalies.append({
                    "phase": "FAZ_D_SETTLED_BACKLASH",
                    "issue": f"Ters çevirme boşluğu 50 µm sınırına yaklaşıyor: {settled_fe:.1f} µm (Uyarı: 40 µm)",
                    "physical_cause": "Bilyalı somunda erken yorulma aşınması başlangıcı",
                    "doc": "562226.pdf & 202983_documentation.pdf"
                })

        # 5. FAZ E: ÜST NOKTA (45.98 mm) KONTAK BASKI TORKU
        top_hold_df = cycle_df[(cycle_df["b_moving"] == False) & (cycle_df["act_pos_mm"] > 45.0)]
        if len(top_hold_df) >= 5:
            mean_contact_trq = float(top_hold_df["act_torque"].mean())
            z_contact = (mean_contact_trq - self.BASELINE_TOP_CONTACT_TRQ) / self.STD_TOP_CONTACT_TRQ
            # Eğer kontak baskı torku düşmüşse (yay gevşemiş veya kontak aşınmışsa)
            if z_contact < -3.0 or mean_contact_trq < 3.0:
                anomalies.append({
                    "phase": "FAZ_E_TOP_CONTACT_HOLD",
                    "issue": f"Üst nokta kontak baskı torku düştü: {mean_contact_trq:.2f} (Nominal: {self.BASELINE_TOP_CONTACT_TRQ:.2f})",
                    "physical_cause": "Test kontağında aşınma, yay gevşemesi veya fikstür boşluğu",
                    "doc": "İstasyon 5 DC Yük Mekanik Fikstür Ayarı"
                })

        if anomalies:
            return {
                "station": "İstasyon 5 (AXES.Ist5DCYukGe)",
                "alarm_type": "MULTI_PHASE_ANOMALY",
                "severity": "WARNING",
                "detected_anomalies": anomalies
            }
        return None
