"""
read_station5_live.py
=====================
Festo EGSL İstasyon 5 (AXES.Ist5DCYukGe) Canlı Değer Okuyucu
100% Salt Okunur (Read-Only)
"""
import os
import pyads
import time
from dotenv import load_dotenv

load_dotenv()

def read_station5():
    plc_ip = os.getenv("PLC_IP", "127.0.0.1")
    ams_net_id = os.getenv("PLC_AMS_NET_ID", "0.0.0.0.1.1")
    plc = pyads.Connection(ams_net_id, pyads.PORT_TC3PLC1, plc_ip)
    plc.open()
    
    try:
        act_pos = plc.read_by_name('AXES.Ist5DCYukGe.NcToPlc.ActPos', pyads.PLCTYPE_LREAL)
        act_velo = plc.read_by_name('AXES.Ist5DCYukGe.NcToPlc.ActVelo', pyads.PLCTYPE_LREAL)
        pos_diff = plc.read_by_name('AXES.Ist5DCYukGe.NcToPlc.PosDiff', pyads.PLCTYPE_LREAL)
        act_torque = plc.read_by_name('AXES.Ist5DCYukGe.NcToPlc.ActTorque', pyads.PLCTYPE_LREAL)
        error_code = plc.read_by_name('AXES.Ist5DCYukGe.NcToPlc.ErrorCode', pyads.PLCTYPE_UDINT)
        state_dword = plc.read_by_name('AXES.Ist5DCYukGe.NcToPlc.StateDWord', pyads.PLCTYPE_DWORD)
        
        # StateDWord Bit Analizi
        b_operational = bool(state_dword & (1 << 0))
        b_homed = bool(state_dword & (1 << 1))
        b_standstill = bool(state_dword & (1 << 2))
        b_moving = bool(state_dword & (1 << 5)) or (abs(act_velo) > 0.5)
        
        # Hareket yönü (Dikey eksen yerçekimi ayrımı)
        if b_moving:
            direction = "YUKARI (Yük Kaldırma / +Velo)" if act_velo > 0 else "AŞAĞI (İniş / -Velo)"
            motion_state = f"HAREKET HALİNDE ({direction})"
        else:
            direction = "DURGUN (Bekleme / Tutma Torku Aktif)"
            motion_state = "BEKLEMEDE (Standstill)"

        return {
            "station": "İstasyon 5 (DC Yük Geçiş Ekseni)",
            "plc_tag_base": "AXES.Ist5DCYukGe.NcToPlc",
            "orientation": "DİKEY (Vertical)",
            "act_pos_mm": round(act_pos, 3),
            "act_velo_mm_s": round(act_velo, 3),
            "pos_diff_um": round(pos_diff * 1000, 2),
            "act_torque": round(act_torque, 2),
            "error_code": error_code,
            "motion_state": motion_state,
            "b_moving": b_moving,
            "b_operational": b_operational,
            "b_homed": b_homed,
            "raw_state_dword": hex(state_dword)
        }
    finally:
        plc.close()

if __name__ == "__main__":
    res = read_station5()
    print("=" * 60)
    print("📡 BECKHOFF TWINCAT ➔ İSTASYON 5 CANLI TELEMETRİ ANLIK GÖRÜNTÜSÜ")
    print("=" * 60)
    for k, v in res.items():
        print(f"  {k:20}: {v}")
    print("=" * 60)
