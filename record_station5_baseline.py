"""
record_station5_baseline.py
===========================
Beckhoff TwinCAT ➔ İstasyon 5 (AXES.Ist5DCYukGe) Referans Veri Toplayıcı
- Örnekleme: 50 ms (20 Hz)
- Süre: 120 saniye (2 dakika, ~2400 örnek)
- Hedef Dosya: istasyon5_referans.csv
- 100% Salt Okunur (Read-Only)
"""
import os
import time
import csv
from datetime import datetime
import pyads
from dotenv import load_dotenv

load_dotenv()

PLC_IP = os.getenv("PLC_IP", "127.0.0.1")
AMS_NET_ID = os.getenv("PLC_AMS_NET_ID", "0.0.0.0.1.1")
PORT = pyads.PORT_TC3PLC1
DURATION_SEC = 120
SAMPLE_INTERVAL_SEC = 0.050  # 50 ms (20 Hz)
OUTPUT_CSV = "istasyon5_referans.csv"

def record_baseline():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] PLC'ye bağlanılıyor: {PLC_IP} ({AMS_NET_ID}:{PORT})...")
    plc = pyads.Connection(AMS_NET_ID, PORT, PLC_IP)
    plc.open()

    print(f"[{datetime.now().strftime('%H:%M:%S')}] Bağlantı açık. 2 dakikalık kayıt başlıyor...")

    header = [
        "timestamp", 
        "act_pos_mm", 
        "act_velo_mm_s", 
        "pos_diff_um", 
        "act_torque", 
        "error_code", 
        "state_dword_hex",
        "b_moving", 
        "direction"
    ]

    samples_collected = 0
    start_time = time.time()

    with open(OUTPUT_CSV, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        f.flush()

        while (time.time() - start_time) < DURATION_SEC:
            loop_start = time.time()
            ts_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]

            try:
                pos = plc.read_by_name("AXES.Ist5DCYukGe.NcToPlc.ActPos", pyads.PLCTYPE_LREAL)
                velo = plc.read_by_name("AXES.Ist5DCYukGe.NcToPlc.ActVelo", pyads.PLCTYPE_LREAL)
                p_diff = plc.read_by_name("AXES.Ist5DCYukGe.NcToPlc.PosDiff", pyads.PLCTYPE_LREAL)
                trq = plc.read_by_name("AXES.Ist5DCYukGe.NcToPlc.ActTorque", pyads.PLCTYPE_LREAL)
                err = plc.read_by_name("AXES.Ist5DCYukGe.NcToPlc.ErrorCode", pyads.PLCTYPE_UDINT)
                sdw = plc.read_by_name("AXES.Ist5DCYukGe.NcToPlc.StateDWord", pyads.PLCTYPE_DWORD)

                b_moving = bool(sdw & (1 << 5)) or (abs(velo) > 0.5)
                if b_moving:
                    direction = "UP" if velo > 0 else "DOWN"
                else:
                    direction = "STANDSTILL"

                writer.writerow([
                    ts_str,
                    round(pos, 4),
                    round(velo, 4),
                    round(p_diff * 1000.0, 3),  # µm cinsinden
                    round(trq, 3),
                    err,
                    hex(sdw),
                    b_moving,
                    direction
                ])
                samples_collected += 1

                # Her 100 örnekte bir (5 sn) diske flush et ve ekrana bas
                if samples_collected % 100 == 0:
                    f.flush()
                    elapsed = time.time() - start_time
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Kaydedilen: {samples_collected} örnek ({elapsed:.1f}s / {DURATION_SEC}s) | Pos: {pos:.2f}mm | Trq: {trq:.2f} | Durum: {direction}")

            except Exception as e:
                print(f"Okuma hatası: {e}")

            elapsed_loop = time.time() - loop_start
            sleep_time = SAMPLE_INTERVAL_SEC - elapsed_loop
            if sleep_time > 0:
                time.sleep(sleep_time)

    plc.close()
    print(f"\n✅ [{datetime.now().strftime('%H:%M:%S')}] 2 Dakikalık Kayıt Tamamlandı!")
    print(f"📁 Toplam {samples_collected} satır '{OUTPUT_CSV}' dosyasına başarıyla yazıldı.")

if __name__ == "__main__":
    record_baseline()
