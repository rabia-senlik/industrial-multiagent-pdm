"""
scan_plc_axes.py
================
TwinCAT 3 ADS Sembol Taraması: PLC üzerindeki tüm eksenleri (pistonları) bulur.
100% Salt Okunur (Read-Only)
"""
import os
import pyads
import re
from dotenv import load_dotenv

load_dotenv()

PLC_IP = os.getenv("PLC_IP", "127.0.0.1")
AMS_NET_ID = os.getenv("PLC_AMS_NET_ID", "0.0.0.0.1.1")
PORT = pyads.PORT_TC3PLC1  # 851

def scan_axes():
    print(f"📡 PLC'ye bağlanılıyor: {PLC_IP} ({AMS_NET_ID}:{PORT})...")
    plc = pyads.Connection(AMS_NET_ID, PORT, PLC_IP)
    plc.open()
    
    try:
        print("🔍 PLC sembol tablosu okunuyor (get_all_symbols)...")
        symbols = plc.get_all_symbols()
        print(f"✅ Toplam {len(symbols)} adet sembol bulundu.")

        # AXES veya NcToPlc içeren sembolleri filtrele
        axes_found = set()
        axis_details = {}

        for sym in symbols:
            name = sym.name
            # Örnek: AXES.Ist5DCYukGe.NcToPlc.ActPos -> AXES.Ist5DCYukGe
            match = re.search(r'(AXES\.[a-zA-Z0-9_]+)', name, re.IGNORECASE)
            if match:
                axis_name = match.group(1)
                axes_found.add(axis_name)
                if axis_name not in axis_details:
                    axis_details[axis_name] = []
                axis_details[axis_name].append(name)
            elif "nctoplc" in name.lower() or "plctonc" in name.lower():
                parts = name.split(".")
                if len(parts) > 1:
                    axes_found.add(parts[0])

        print(f"\n🎯 KEŞFEDİLEN EKSEN / PİSTON SAYISI: {len(axes_found)}")
        print("=" * 70)
        
        sorted_axes = sorted(list(axes_found))
        results = []

        for idx, axis in enumerate(sorted_axes, 1):
            # Temel değişkenleri okumayı dene (Read-Only)
            pos_tag = f"{axis}.NcToPlc.ActPos"
            trq_tag = f"{axis}.NcToPlc.ActTorque"
            err_tag = f"{axis}.NcToPlc.ErrorCode"
            velo_tag = f"{axis}.NcToPlc.ActVelo"

            status_str = "Bilinmiyor"
            act_pos = None
            act_trq = None
            err_code = None

            try:
                act_pos = plc.read_by_name(pos_tag, pyads.PLCTYPE_LREAL)
                act_trq = plc.read_by_name(trq_tag, pyads.PLCTYPE_LREAL)
                err_code = plc.read_by_name(err_tag, pyads.PLCTYPE_UDINT)
                status_str = "🟢 Aktif / Okunabiliyor"
            except Exception as e:
                status_str = f"⚠️ Okunamadı ({e})"

            res_item = {
                "index": idx,
                "axis_tag": axis,
                "status": status_str,
                "act_pos": round(act_pos, 2) if act_pos is not None else "N/A",
                "act_torque": round(act_trq, 2) if act_trq is not None else "N/A",
                "error_code": err_code if err_code is not None else "N/A"
            }
            results.append(res_item)

            print(f"Piston #{idx}: {axis}")
            print(f"  Durum       : {status_str}")
            if act_pos is not None:
                print(f"  Konum (mm)  : {act_pos:.2f} mm")
                print(f"  Tork (%)    : %{act_trq:.2f}")
                print(f"  Hata Kodu   : {err_code}")
            print("-" * 70)

        # Eğer AXES altında değilse, Istasyon veya Piston araması
        if not axes_found:
            print("⚠️ 'AXES' altında eksen bulunamadı, genel 'Ist' sembolleri taranıyor...")
            ist_symbols = [s.name for s in symbols if "ist" in s.name.lower() or "axis" in s.name.lower()]
            print(f"İlgili semboller: {ist_symbols[:20]}")

    finally:
        plc.close()
        print("🔌 PLC bağlantısı güvenle kapatıldı.")

if __name__ == "__main__":
    scan_axes()
