"""
app.py
======
Festo EGSL İstasyon 5 (AXES.Ist5DCYukGe) Kestirimci Bakım & Çoklu Ajan Karar Kokpiti
- Sekme 1: 🎯 İstasyon 5 - Canlı Anomali Test & RAG İş Emri Merkezi (Token Streaming)
- Sekme 2: 📈 Saha CSV Verisi & 4-Fazlı Analiz (istasyon5_referans.csv)
- Sekme 3: 🔄 Redis Streams & OT Mimari Durumu (factory:istasyon5:stream)
"""

import streamlit as st
import streamlit.components.v1 as components
import time
import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from festo_pipeline import FestoProductionPipeline, FAULT_TO_RAG_QUERY
from plc_gateway import IndustrialPLCGateway, STATIONS
from streamlit_autorefresh import st_autorefresh

st.set_page_config(
    page_title="Ferel Elektronik Elabo 2 — Kestirimci Bakım Kokpiti",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Modern Endüstriyel Arayüz Stili (Büyük ve Okunaklı Punto)
st.markdown("""
<style>
    /* Genel Arayüz ve Tipografi */
    html, body, [class*="css"], .stMarkdown p {
        font-size: 1.05rem !important;
        line-height: 1.6 !important;
    }
    .main-header { 
        font-size: 2.2rem; 
        font-weight: 800; 
        color: #F8FAFC !important; 
        margin-bottom: 0.4rem; 
        letter-spacing: -0.5px;
    }
    .sub-title { 
        color: #475569; 
        font-size: 1.05rem; 
        font-weight: 500;
        margin-bottom: 1.2rem; 
    }
    .card { 
        background: #FFFFFF; 
        border: 1px solid #CBD5E1; 
        border-radius: 10px; 
        padding: 20px; 
        margin-bottom: 18px; 
        box-shadow: 0 1px 4px rgba(0,0,0,0.06); 
    }
    .stButton button {
        font-size: 1.02rem !important;
        font-weight: 600 !important;
        padding: 0.65rem 1rem !important;
    }
    /* Canlı İş Emri Chat Message Kutusu - %100 Kararlı ve Asla Taşmayan Düzen */
    div[data-testid="stChatMessage"] {
        background-color: #0F172A !important;
        border: 1px solid #334155 !important;
        border-left: 6px solid #F59E0B !important;
        border-radius: 12px !important;
        padding: 22px 26px !important;
        margin-top: 14px !important;
        color: #F8FAFC !important;
    }
    div[data-testid="stChatMessageAvatar"] {
        background-color: #1E293B !important;
        border: 1px solid #475569 !important;
    }
    div[data-testid="stChatMessage"] p, div[data-testid="stChatMessage"] li {
        color: #F1F5F9 !important;
        font-size: 1.10rem !important;
        line-height: 1.75 !important;
    }
    div[data-testid="stChatMessage"] strong, div[data-testid="stChatMessage"] b {
        color: #FDE047 !important;
    }
    div[data-testid="stChatMessage"] h3, div[data-testid="stChatMessage"] h4 {
        color: #FBBF24 !important;
        margin-top: 0 !important;
        margin-bottom: 0.8rem !important;
    }
        margin-bottom: 0.8rem !important;
    }
</style>
""", unsafe_allow_html=True)

# 1. GERÇEK ZAMANLI PLC BAĞLANTI DURUMU VE HAT ÇALIŞMA DURUMU KONTROLÜ
gw = IndustrialPLCGateway()
is_online = gw.is_plc_online()

live_summary = {}
if gw.redis_client:
    try:
        raw_sum = gw.redis_client.get("factory:live_stations_summary")
        if raw_sum:
            live_summary = json.loads(raw_sum)
    except Exception:
        live_summary = {}

# Hat Çalışma / Hareket Durumu Analizi (8 Saniyelik Endüstriyel Hafıza & Döner Tabla Dahil)
line_op = "STANDSTILL"
if gw.redis_client:
    try:
        raw_op = gw.redis_client.get("factory:line_operational_status")
        if raw_op:
            line_op = raw_op
    except Exception:
        pass

any_error = any(s.get("error_code", 0) != 0 for s in live_summary.values())

if any_error:
    line_badge = '<span style="background:#FEF2F2; color:#991B1B; border:1px solid #FECACA; padding:6px 12px; border-radius:20px; font-weight:700; font-size:0.85rem; margin-right:6px;">🛑 HAT ARIZA / DURDU</span>'
elif line_op == "RUNNING":
    line_badge = '<span style="background:#ECFDF5; color:#065F46; border:1px solid #A7F3D0; padding:6px 12px; border-radius:20px; font-weight:700; font-size:0.85rem; margin-right:6px;">⚙️ MAKİNE ÇALIŞIYOR (DÖNGÜDE)</span>'
else:
    line_badge = '<span style="background:#F1F5F9; color:#475569; border:1px solid #CBD5E1; padding:6px 12px; border-radius:20px; font-weight:700; font-size:0.85rem; margin-right:6px;">⏸️ MAKİNE BEKLEMEDE (DURGUN)</span>'

plc_badge = '<span style="background:#ECFDF5; color:#065F46; border:1px solid #A7F3D0; padding:6px 12px; border-radius:20px; font-weight:700; font-size:0.85rem;">🟢 PLC CANLI (TwinCAT ADS)</span>' if is_online else '<span style="background:#FEF2F2; color:#991B1B; border:1px solid #FECACA; padding:6px 12px; border-radius:20px; font-weight:700; font-size:0.85rem;">🔴 PLC KOPUK</span>'

col_title, col_stat = st.columns([2, 1])
with col_title:
    st.markdown('<div class="main-header">⚡ Ferel Elektronik Elabo 2 — Kestirimci Bakım Kokpiti</div>', unsafe_allow_html=True)

with col_stat:
    st.markdown(f'<div style="text-align: right; padding-top: 10px;">{line_badge} {plc_badge}</div>', unsafe_allow_html=True)

if "selected_station" not in st.session_state:
    st.session_state.selected_station = "ist5"

# İki yönlü senkronizasyon: Kart tıklaması ile sol menü seçimi birbirine tam kilitlensin
if "sidebar_target_station_selector" in st.session_state and st.session_state.sidebar_target_station_selector != st.session_state.selected_station:
    st.session_state.sidebar_target_station_selector = st.session_state.selected_station

STATION_STROKES = {
    "ist3": "45.0 mm",
    "ist4": "46.0 mm",
    "ist5": "46.0 mm",
    "ist6": "45.0 mm",
    "ist7": "45.0 mm",
    "ist8": "45.0 mm",
    "ist9": "58.8 mm",
    "ist11": "62.0 mm"
}

with st.sidebar:
    st.markdown("## 🎛️ Anomali & Test Merkezi")
    st.caption("Üretim ortamında gerçek pistonu bozmadan, hızlı test senaryolarını veya slider değerlerini buradan sisteme gönderin.")

    cur_keys = list(STATIONS.keys())
    cur_idx = cur_keys.index(st.session_state.selected_station) if st.session_state.selected_station in cur_keys else 2
    selected_target_station = st.selectbox(
        "🎯 Aktif İstasyon / Piston:",
        options=cur_keys,
        index=cur_idx,
        format_func=lambda x: STATIONS[x]["name"],
        key="sidebar_target_station_selector"
    )
    if selected_target_station != st.session_state.selected_station:
        st.session_state.selected_station = selected_target_station
        st.rerun()

    st_meta_target = STATIONS[st.session_state.selected_station]
    cur_stroke = STATION_STROKES.get(selected_target_station, "46.0 mm")

    # 1. HIZLI TEST BUTONLARI (SOL MENÜDE)
    with st.expander("⚡ Hızlı Hata Senaryoları (Butonlar)", expanded=True):
        st.markdown(f"**🔴 1. Katman: Donanımsal Acil Duruş** ({selected_target_station.upper()})")
        if st.button("🚨 Sürücü Hatası / STO (0x4357)", use_container_width=True):
            st.session_state.selected_station = selected_target_station
            st.session_state.sidebar_target_station_selector = selected_target_station
            st.session_state.active_event = {
                "event_id": f"ALM-{int(time.time())}-ERR-STO",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "CRITICAL_LAYER_1",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "SURUCU_DONANIM_ARIZASI_VE_STO",
                    "phase": "STANDSTILL_TRIPPED",
                    "position_range_mm": "22.40 mm",
                    "metric": "error_code",
                    "baseline_mean": 0,
                    "baseline_std": 0,
                    "observed_mean": "0x4357 (Aşırı Akım / STO)",
                    "z_score": "N/A (Donanımsal Hata)",
                    "consecutive_cycles": 1
                }
            }
            st.session_state.run_stream = True
            st.rerun()

        if st.button("💥 Sert Sıkışma & Çarpışma", use_container_width=True):
            st.session_state.selected_station = selected_target_station
            st.session_state.sidebar_target_station_selector = selected_target_station
            st.session_state.active_event = {
                "event_id": f"ALM-{int(time.time())}-SIKISMA",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "CRITICAL_LAYER_1",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "SERT_MEKANIK_SIKISMA_VE_CARPISMA",
                    "phase": "UP_MOTION_BLOCKED",
                    "position_range_mm": f"{float(cur_stroke.replace(' mm','')) * 0.4:.1f} mm (Kilitlenme Noktası)",
                    "metric": "act_torque_pct",
                    "baseline_mean": 7.56,
                    "baseline_std": 1.65,
                    "observed_mean": 28.50,
                    "z_score": 12.69,
                    "consecutive_cycles": 1
                }
            }
            st.session_state.run_stream = True
            st.rerun()

        st.markdown("**🟡 2. Katman: Kestirimci Bakım Uyarıları**")
        if st.button("⚡ 1. 15-20 mm Kasıntı (%11.45)", use_container_width=True):
            st.session_state.selected_station = selected_target_station
            st.session_state.sidebar_target_station_selector = selected_target_station
            st.session_state.active_event = {
                "event_id": f"ALM-{int(time.time())}-KASINTI",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI",
                    "phase": "UP_CRUISE",
                    "position_range_mm": "15.0 - 20.0 mm",
                    "metric": "act_torque_pct",
                    "baseline_mean": 7.00,
                    "baseline_std": 0.85,
                    "observed_mean": 11.45,
                    "z_score": 5.23,
                    "consecutive_cycles": 4
                }
            }
            st.session_state.run_stream = True
            st.rerun()

        if st.button("⚡ 2. Ray Kirlenmesi (%14.20)", use_container_width=True):
            st.session_state.selected_station = selected_target_station
            st.session_state.sidebar_target_station_selector = selected_target_station
            st.session_state.active_event = {
                "event_id": f"ALM-{int(time.time())}-KIRLENME",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "KILAVUZ_RAY_KIRLENMESI",
                    "phase": "UP_CRUISE",
                    "position_range_mm": f"0.0 - {cur_stroke} (Tüm Strok)",
                    "metric": "act_torque_pct",
                    "baseline_mean": 7.56,
                    "baseline_std": 1.65,
                    "observed_mean": 14.20,
                    "z_score": 4.02,
                    "consecutive_cycles": 3
                }
            }
            st.session_state.run_stream = True
            st.rerun()

        if st.button("⚡ 3. Somun Boşluk (45.2 µm)", use_container_width=True):
            st.session_state.selected_station = selected_target_station
            st.session_state.sidebar_target_station_selector = selected_target_station
            st.session_state.active_event = {
                "event_id": f"ALM-{int(time.time())}-BACKLASH",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "BOSLUK_ARTISI_VE_BACKLASH",
                    "phase": "SETTLED_BACKLASH",
                    "position_range_mm": "Duruş Noktası (0.0 mm)",
                    "metric": "pos_diff_um",
                    "baseline_mean": 0.45,
                    "baseline_std": 0.20,
                    "observed_mean": 45.20,
                    "z_score": 4.80,
                    "consecutive_cycles": 5
                }
            }
            st.session_state.run_stream = True
            st.rerun()

        if st.button("⚡ 4. Test Kontağı Gevşemesi (%2.10)", use_container_width=True):
            st.session_state.selected_station = selected_target_station
            st.session_state.sidebar_target_station_selector = selected_target_station
            st.session_state.active_event = {
                "event_id": f"ALM-{int(time.time())}-KONTAK",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "YAY_BASKI_SAPMASI",
                    "phase": "TOP_CONTACT_HOLD",
                    "position_range_mm": f"{cur_stroke} (Tepe Noktası)",
                    "metric": "act_torque_pct",
                    "baseline_mean": 5.80,
                    "baseline_std": 1.10,
                    "observed_mean": 2.10,
                    "z_score": -3.36,
                    "consecutive_cycles": 3
                }
            }
            st.session_state.run_stream = True
            st.rerun()

    # 2. ÖZEL SLIDER AYAR ALANI
    with st.expander("🎚️ İnce Ayarlı Slider Simülatörü", expanded=False):
        sim_choice = st.selectbox(
            "Simüle Edilecek Hata Modu",
            [
                "⚡ Kılavuz Ray Kirlenmesi (Tork Artışı)",
                "⚡ 15-20 mm Mekanik Kasıntı (Lokal Tork)",
                "⚡ Somun Boşluk Aşınması (Backlash)",
                "⚡ Test Kontağı Yay Gevşemesi (Tepe Torku)",
                "🚨 Sürücü Donanım Hatası / STO (Kırmızı)",
                "💥 Sert Mekanik Sıkışma & Çarpışma (Kırmızı)"
            ]
        )

        sidebar_event = None

        if "Ray Kirlenmesi" in sim_choice:
            s_val = st.slider("Ölçülen UP_CRUISE Torku (%)", min_value=7.5, max_value=22.0, value=14.2, step=0.1)
            s_z = (s_val - 7.56) / 1.65
            st.info(f"📈 Otomatik Z-Score: **{s_z:+.2f}σ** (Eşik: >3.0σ)")
            sidebar_event = {
                "event_id": f"ALM-SLIDER-{int(time.time())}-KIRLENME",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "KILAVUZ_RAY_KIRLENMESI",
                    "phase": "UP_CRUISE",
                    "position_range_mm": "0.0 - 46.0 (Tüm Strok)",
                    "metric": "act_torque_pct",
                    "baseline_mean": 7.56,
                    "baseline_std": 1.65,
                    "observed_mean": round(s_val, 2),
                    "z_score": round(s_z, 2),
                    "consecutive_cycles": 3
                }
            }

        elif "Kasıntı" in sim_choice:
            s_val = st.slider("15-20 mm Lokal Torku (%)", min_value=7.0, max_value=20.0, value=11.45, step=0.1)
            s_z = (s_val - 7.00) / 0.85
            st.info(f"📈 Otomatik Z-Score: **{s_z:+.2f}σ** (Eşik: >4.0σ)")
            sidebar_event = {
                "event_id": f"ALM-SLIDER-{int(time.time())}-KASINTI",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI",
                    "phase": "UP_CRUISE",
                    "position_range_mm": "15.0 - 20.0",
                    "metric": "act_torque_pct",
                    "baseline_mean": 7.00,
                    "baseline_std": 0.85,
                    "observed_mean": round(s_val, 2),
                    "z_score": round(s_z, 2),
                    "consecutive_cycles": 4
                }
            }

        elif "Boşluk" in sim_choice:
            s_val = st.slider("Duruş Takip Hatası / Boşluk (µm)", min_value=0.45, max_value=70.0, value=45.2, step=0.5)
            s_z = (s_val - 0.45) / 0.20
            st.info(f"📈 Otomatik Z-Score: **{s_z:+.2f}σ** (Katalog Limiti: 50.0 µm)")
            sidebar_event = {
                "event_id": f"ALM-SLIDER-{int(time.time())}-BACKLASH",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "BOSLUK_ARTISI_VE_BACKLASH",
                    "phase": "SETTLED_BACKLASH",
                    "position_range_mm": "Duruş Noktası (0.0 mm)",
                    "metric": "pos_diff_um",
                    "baseline_mean": 0.45,
                    "baseline_std": 0.20,
                    "observed_mean": round(s_val, 2),
                    "z_score": round(s_z, 2),
                    "consecutive_cycles": 5
                }
            }

        elif "Yay" in sim_choice:
            s_val = st.slider("45.98 mm Tepe Tutma Torku (%)", min_value=0.5, max_value=12.0, value=2.1, step=0.1)
            s_z = (s_val - 5.80) / 1.10
            st.info(f"📈 Otomatik Z-Score: **{s_z:+.2f}σ** (Tolerans: %3.0 - %9.5)")
            sidebar_event = {
                "event_id": f"ALM-SLIDER-{int(time.time())}-KONTAK",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "WARNING_LAYER_2",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "YAY_BASKI_SAPMASI",
                    "phase": "TOP_CONTACT_HOLD",
                    "position_range_mm": "45.98 mm (Tepe Noktası)",
                    "metric": "act_torque_pct",
                    "baseline_mean": 5.80,
                    "baseline_std": 1.10,
                    "observed_mean": round(s_val, 2),
                    "z_score": round(s_z, 2),
                    "consecutive_cycles": 3
                }
            }

        elif "Sürücü" in sim_choice:
            st.warning("⚠️ ErrorCode: 0x4357 (Aşırı Akım / STO Açık). Eksen enerjisi kesilmiş donanım arızası simüle edilecek.")
            sidebar_event = {
                "event_id": f"ALM-SLIDER-{int(time.time())}-ERR-STO",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "CRITICAL_LAYER_1",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "SURUCU_DONANIM_ARIZASI_VE_STO",
                    "phase": "STANDSTILL_TRIPPED",
                    "position_range_mm": "22.40 mm",
                    "metric": "error_code",
                    "baseline_mean": 0,
                    "baseline_std": 0,
                    "observed_mean": "0x4357 (Aşırı Akım / STO)",
                    "z_score": "N/A",
                    "consecutive_cycles": 1
                }
            }

        elif "Sıkışma" in sim_choice:
            st.error("💥 Kızağın 18.50 mm yolunda sert mekanik kilitlenme ve aşırı tork (> %25.0) simüle edilecek.")
            sidebar_event = {
                "event_id": f"ALM-SLIDER-{int(time.time())}-SIKISMA",
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                "severity": "CRITICAL_LAYER_1",
                "station": {"id": selected_target_station.upper(), "name": st_meta_target["name"], "plc_axis": st_meta_target["tag"], "hardware_model": "Festo EGSL-BS-45-200-3P", "orientation": "VERTICAL_Z"},
                "anomaly_diagnosis": {
                    "fault_code": "SERT_MEKANIK_SIKISMA_VE_CARPISMA",
                    "phase": "UP_MOTION_BLOCKED",
                    "position_range_mm": "18.50 mm (Kilitlenme Noktası)",
                    "metric": "act_torque_pct",
                    "baseline_mean": 7.56,
                    "baseline_std": 1.65,
                    "observed_mean": 28.50,
                    "z_score": 12.69,
                    "consecutive_cycles": 1
                }
            }

        if st.button(f"🚀 Slider Değerini {st_meta_target['name']}'e Gönder", use_container_width=True, type="primary"):
            if sidebar_event:
                st.session_state.selected_station = selected_target_station
                st.session_state.sidebar_target_station_selector = selected_target_station
                st.session_state.active_event = sidebar_event
                st.session_state.run_stream = True
                st.rerun()

    st.markdown("---")
    st.markdown("### ⚡ Canlı HMI & Telemetri")
    st.caption("🟢 **0-Yenileme Akıcı Mod Aktif**: Piston konumları ve torklar sayfayı hiç yenilemeden 250ms'de bir canlı güncellenir (0 kasma, 0 donma).")
    if st.button("🔄 Arayüzü Sıfırdan Yenile", use_container_width=True):
        st.rerun()

    st.markdown("---")
    st.markdown("### ⚙️ Sistem Yönetimi")
    if st.button("🔄 RAG & Vektör Veritabanını Yenile", use_container_width=True):
        st.cache_resource.clear()
        st.success("Bilgi tabanı ve RAG modelleri başarıyla yenilendi!")
        st.rerun()

# Session State & Cache Resource
@st.cache_resource(show_spinner=False)
def get_pipeline():
    return FestoProductionPipeline(model_name="qwen2.5:3b")

pipeline = get_pipeline()

if "active_event" not in st.session_state:
    st.session_state.active_event = None
if "run_stream" not in st.session_state:
    st.session_state.run_stream = False

# SEKME TANIMLARI
tab_test, tab_stream = st.tabs([
    "🎯 Anomali Test & RAG İş Emri Merkezi",
    "📈 Canlı Eksen Grafikleri & Telemetri"
])

# =====================================================================
# SEKME 1: ANOMALİ TEST & RAG İŞ EMRİ MERKEZİ (TOKEN STREAMING)
# =====================================================================
with tab_test:
    # 8-İSTASYON CANLI ANDON KOKPİTİ
    st.markdown(f"#### 🚦 8-İstasyon Test Hattı Canlı Andon Paneli &nbsp;&nbsp; {line_badge}", unsafe_allow_html=True)
    
    live_summary = {}
    if gw.redis_client:
        try:
            raw_sum = gw.redis_client.get("factory:live_stations_summary")
            if raw_sum:
                live_summary = json.loads(raw_sum)
        except Exception:
            live_summary = {}

    ev = st.session_state.active_event
    current_focus = st.session_state.selected_station

    active_fault_st = ev.get("station", {}).get("id", "").lower() if ev else ""
    active_fault_sev = str(ev.get("severity", "")) if ev else ""

    # HTML5 & JS 0-Yenileme Canlı Andon Kartları Paneli (DOM üzerinden 250ms akıcı canlı telemetri)
    andon_cards_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
        body {{ background: transparent; overflow: hidden; }}
        .grid-container {{
            display: grid;
            grid-template-columns: repeat(8, 1fr);
            gap: 8px;
            padding: 4px;
        }}
        .andon-card {{
            border-radius: 9px;
            padding: 10px 4px;
            text-align: center;
            transition: border-color 0.15s, background-color 0.15s;
            user-select: none;
        }}
        .sel-tag {{
            font-size: 0.68rem;
            font-weight: 800;
            margin-bottom: 2px;
            min-height: 14px;
        }}
        .st-title {{
            font-weight: 800;
            font-size: 0.95rem;
            color: #0F172A;
        }}
        .st-desc {{
            font-size: 0.68rem;
            color: #475569;
            margin-bottom: 4px;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}
        .st-badge {{
            display: inline-block;
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 700;
            font-size: 0.68rem;
            color: white;
            margin-bottom: 6px;
        }}
        .st-pos {{
            font-size: 0.85rem;
            color: #1E293B;
            font-weight: 500;
        }}
        .st-trq {{
            font-size: 0.85rem;
            color: #1E293B;
            font-weight: 500;
        }}
    </style>
    </head>
    <body>
    <div class="grid-container">
    """

    for st_id, st_meta in STATIONS.items():
        st_upper = st_id.upper()
        sop_desc = st_meta["sop_target"]
        is_sel = (st_id == current_focus)
        sel_style = "color:#0284C7; font-weight:800;" if is_sel else "color:transparent;"
        sel_text = "★ AKTİF SEÇİM" if is_sel else "&nbsp;"
        focus_border = "border: 3px solid #38BDF8; box-shadow: 0 0 10px rgba(56,189,248,0.4);" if is_sel else "border: 2px solid #22C55E;"
        init_bg = "#F8FAFC" if st_id in ["ist6", "ist7", "ist8"] else "#F0FDF4"
        init_badge = "⚪ BYPASS" if st_id in ["ist6", "ist7", "ist8"] else "🟢 NORMAL"
        init_badge_bg = "#64748B" if st_id in ["ist6", "ist7", "ist8"] else "#16A34A"

        andon_cards_html += f"""
        <div id="card_{st_id}" class="andon-card" style="background:{init_bg}; {focus_border};">
            <div id="sel_{st_id}" class="sel-tag" style="{sel_style}">{sel_text}</div>
            <div class="st-title">{st_upper}</div>
            <div class="st-desc" title="{sop_desc}">{sop_desc}</div>
            <div id="badge_{st_id}" class="st-badge" style="background:{init_badge_bg};">{init_badge}</div>
            <div id="pos_{st_id}" class="st-pos"><b>0.0</b> mm ⏸️</div>
            <div id="trq_{st_id}" class="st-trq">Tork: <b>%0.0</b></div>
        </div>
        """

    andon_cards_html += f"""
    </div>
    <script>
    const STATIONS = ["ist3", "ist4", "ist5", "ist6", "ist7", "ist8", "ist9", "ist11"];
    const BYPASSED = ["ist6", "ist7", "ist8"];
    const CURRENT_FOCUS = "{current_focus}";
    const FAULT_ST = "{active_fault_st}";
    const FAULT_SEV = "{active_fault_sev}";

    async function pollLiveTelemetry() {{
        try {{
            const host = window.location.hostname || 'localhost';
            const res = await fetch('http://' + host + ':8506/', {{ cache: 'no-store' }});
            if (!res.ok) return;
            const data = await res.json();
            const lineOp = data.line_op || 'STANDSTILL';
            const stData = data.stations || {{}};

            for (const stId of STATIONS) {{
                const s = stData[stId] || {{}};
                const rawPos = parseFloat(s.act_pos_mm || 0);
                const posVal = Math.abs(rawPos) < 0.4 ? 0.0 : rawPos;
                const trqVal = parseFloat(s.act_torque || 0);
                const direct = s.direction || 'STANDSTILL';
                const errCode = parseInt(s.error_code || 0);

                let dirIcon = '⏸️';
                if (direct === 'UP') dirIcon = '⬆️';
                else if (direct === 'DOWN') dirIcon = '⬇️';

                const cardEl = document.getElementById('card_' + stId);
                const badgeEl = document.getElementById('badge_' + stId);
                const posEl = document.getElementById('pos_' + stId);
                const trqEl = document.getElementById('trq_' + stId);
                if (!cardEl) continue;

                const isSelected = (stId === CURRENT_FOCUS);
                const isFault = (stId === FAULT_ST);
                const isBypassed = BYPASSED.includes(stId);

                let cardBg = '#F0FDF4';
                let cardBorder = '#22C55E';
                let badgeText = '🟢 NORMAL';
                let badgeBg = '#16A34A';

                if (isFault) {{
                    cardBg = (FAULT_SEV.includes('1') || FAULT_SEV.includes('CRIT')) ? '#FEF2F2' : '#FFFBEB';
                    cardBorder = (FAULT_SEV.includes('1') || FAULT_SEV.includes('CRIT')) ? '#EF4444' : '#F59E0B';
                    badgeText = (FAULT_SEV.includes('1') || FAULT_SEV.includes('CRIT')) ? '🔴 ACİL' : '🟡 UYARI';
                    badgeBg = cardBorder;
                }} else if (errCode !== 0) {{
                    cardBg = '#FEF2F2';
                    cardBorder = '#EF4444';
                    badgeText = '🔴 HATA';
                    badgeBg = '#EF4444';
                }} else if (isBypassed) {{
                    cardBg = '#F8FAFC';
                    cardBorder = '#94A3B8';
                    badgeText = '⚪ BYPASS';
                    badgeBg = '#64748B';
                }} else if (lineOp === 'STANDSTILL') {{
                    cardBg = '#F8FAFC';
                    cardBorder = '#94A3B8';
                    badgeText = '⏸️ BEKLEMEDE';
                    badgeBg = '#64748B';
                }} else if (stId === 'ist9') {{
                    // İstasyon 9 (Mini Fonksiyon) Faz Bazlı Özel Tork Eşikleri
                    if (posVal > 50.0) {{
                        // Tepe Test Baskı Fazı (Nominal: %16 - %26)
                        if (trqVal > 35.0) {{
                            cardBg = '#FEF2F2'; cardBorder = '#EF4444'; badgeText = '🔴 AŞIRI BASKI'; badgeBg = '#EF4444';
                        }} else if (trqVal < 10.0 && direct === 'STANDSTILL') {{
                            cardBg = '#FFFBEB'; cardBorder = '#F59E0B'; badgeText = '🟡 YAY GEVŞEK'; badgeBg = '#F59E0B';
                        }}
                    }} else if (direct === 'UP') {{
                        // Kılavuz Seyir Fazı (Nominal: %4 - %9)
                        if (trqVal > 20.0) {{
                            cardBg = '#FEF2F2'; cardBorder = '#EF4444'; badgeText = '🔴 SIKIŞMA'; badgeBg = '#EF4444';
                        }} else if (trqVal > 12.0) {{
                            cardBg = '#FFFBEB'; cardBorder = '#F59E0B'; badgeText = '🟡 KİRLENME'; badgeBg = '#F59E0B';
                        }}
                    }}
                }} else if (stId !== 'ist11') {{
                    // Diğer Standart Eksenler (İstasyon 3, 4, 5)
                    if (trqVal > 20.0) {{
                        cardBg = '#FEF2F2'; cardBorder = '#EF4444'; badgeText = '🔴 AŞIRI TORK'; badgeBg = '#EF4444';
                    }} else if (trqVal > 12.0) {{
                        cardBg = '#FFFBEB'; cardBorder = '#F59E0B'; badgeText = '🟡 SÜRTÜNME'; badgeBg = '#F59E0B';
                    }}
                }}

                if (isSelected) {{
                    cardEl.style.border = '3px solid #38BDF8';
                    cardEl.style.boxShadow = '0 0 10px rgba(56,189,248,0.45)';
                }} else {{
                    cardEl.style.border = '2px solid ' + cardBorder;
                    cardEl.style.boxShadow = 'none';
                }}
                cardEl.style.background = cardBg;
                badgeEl.innerText = badgeText;
                badgeEl.style.background = badgeBg;

                posEl.innerHTML = '<b>' + posVal.toFixed(1) + '</b> mm ' + dirIcon;
                trqEl.innerHTML = 'Tork: <b>%' + trqVal.toFixed(1) + '</b>';
            }}
        }} catch(e) {{
        }} finally {{
            // İstek tamamlandıktan 300ms sonra yenisini başlat (İstek çakışması ve kuyruk şişmesi yaşanmaz)
            setTimeout(pollLiveTelemetry, 300);
        }}
    }}

    // İlk çağrı ile döngüyü başlat
    pollLiveTelemetry();
    </script>
    </body>
    </html>
    """

    components.html(andon_cards_html, height=175)
    st.markdown('<div style="margin-bottom: 8px;"></div>', unsafe_allow_html=True)

    # İSTASYON SEÇİM BUTONLARI (Alt Satır)
    sel_cols = st.columns(len(STATIONS))
    for idx, (st_id, st_meta) in enumerate(STATIONS.items()):
        with sel_cols[idx]:
            is_sel = (st_id == current_focus)
            if st.button("Seçildi" if is_sel else "İncele ➔", key=f"btn_st_sel_{st_id}", use_container_width=True, type="primary" if is_sel else "secondary"):
                st.session_state.selected_station = st_id
                st.session_state.sidebar_target_station_selector = st_id
                st.rerun()

    # İNCELENEN / ODAKLANILAN İSTASYONUN BÜYÜTÜLMÜŞ DETAY KARTI
    foc_st_id = st.session_state.selected_station
    foc_st_meta = STATIONS[foc_st_id]
    foc_data = live_summary.get(foc_st_id, {})
    is_foc_faulted = ev and ev.get("station", {}).get("id", "").lower() == foc_st_id
    foc_cycling = foc_data.get("is_cycling", False)

    foc_bypassed = foc_st_id in ["ist6", "ist7", "ist8"]

    if is_foc_faulted:
        sev = str(ev.get("severity", "WARNING_LAYER_2"))
        diag = ev.get("anomaly_diagnosis", {})
        f_code = diag.get("fault_code", "BİLİNMEYEN_ARIZA")
        if "1" in sev or "CRIT" in sev:
            status_bg = "#FEF2F2"
            status_border = "#EF4444"
            status_title_color = "#991B1B"
            status_badge = f"🔴 1. KATMAN ACİL DURUŞ — {foc_st_meta['name']}"
            status_desc = f"Kritik Hata: {f_code} | Donanım hatası veya mekanik sıkışma nedeniyle eksen enerjisi kesildi!"
            z_score_text = str(diag.get("z_score", "ACİL"))
            metric_text = f"Ölçülen: {diag.get('observed_mean')} | Faz: {diag.get('phase')}"
            state_text = f"DURDURULDU ({foc_st_meta['tag']} Enerjisi Yok)"
        else:
            status_bg = "#FFFBEB"
            status_border = "#F59E0B"
            status_title_color = "#92400E"
            status_badge = f"🟡 2. KATMAN ERKEN UYARI — {foc_st_meta['name']}"
            status_desc = f"Kestirimci Bakım: {f_code} | İstatiksel sapma tespit edildi. Piston üretimde ÇALIŞMAYA DEVAM EDİYOR."
            z_score_text = f"{diag.get('z_score')}σ"
            metric_text = f"Ölçülen: {diag.get('observed_mean')} | Ref: {diag.get('baseline_mean')}"
            state_text = f"Üretimde ÇALIŞIYOR ({foc_st_meta['tag']} Takipte)"
    elif foc_bypassed:
        foc_pos = float(foc_data.get('act_pos_mm', 0.0))
        if abs(foc_pos) < 0.4:
            foc_pos = 0.0
        foc_trq = float(foc_data.get('act_torque', 0.0))
        status_bg = "#F8FAFC"
        status_border = "#94A3B8"
        status_title_color = "#334155"
        status_badge = f"⚪ DEVRE DIŞI / BYPASS — {foc_st_meta['name']}"
        status_desc = f"{foc_st_meta['sop_target']} ekseni mevcut test reçetesinde kullanılmıyor (0.0 mm). Herhangi bir donanımsal arıza bulunmuyor (ErrorCode: 0)."
        z_score_text = "0.00σ"
        metric_text = f"Durgun Tork: %{foc_trq:.1f} | Konum: {foc_pos:.1f} mm"
        state_text = f"Devre Dışı / Bypass (STANDSTILL)"
    elif line_op == "STANDSTILL":
        foc_pos = float(foc_data.get('act_pos_mm', 0.0))
        if abs(foc_pos) < 0.4:
            foc_pos = 0.0
        foc_trq = float(foc_data.get('act_torque', 0.0))
        status_bg = "#F8FAFC"
        status_border = "#94A3B8"
        status_title_color = "#334155"
        status_badge = f"⏸️ MAKİNE BEKLEMEDE (DURGUN) — {foc_st_meta['name']}"
        status_desc = f"Makine duruş pozisyonunda. {foc_st_meta['sop_target']} ekseni bir sonraki üretim startını bekliyor (ErrorCode: 0)."
        z_score_text = "0.00σ"
        metric_text = f"Durgun Tork: %{foc_trq:.1f} | Konum: {foc_pos:.1f} mm"
        state_text = f"Makine Beklemede (STANDSTILL)"
    else:
        foc_pos = float(foc_data.get('act_pos_mm', 0.0))
        if abs(foc_pos) < 0.4:
            foc_pos = 0.0
        foc_trq = float(foc_data.get('act_torque', 0.0))
        if abs(foc_trq) < 0.05:
            foc_trq = 0.0

        # Faz ve İstasyona Özel Dinamik Altın Referans Parametreleri
        if foc_st_id == "ist9":
            # İstasyon 9: Mini Fonksiyon Test Pistonu (Yaylı baskı fazı vardır)
            if foc_pos > 50.0:
                ref_mean = 21.0
                ref_std = 2.5
                phase_label = "Tepe Fonksiyon Test Baskısı"
            elif foc_trq >= 0:
                ref_mean = 6.2
                ref_std = 1.4
                phase_label = "Kılavuz Ray Seyri (Yukarı)"
            else:
                ref_mean = -8.5
                ref_std = 3.0
                phase_label = "Taban Duruş / Frenleme"
        elif foc_st_id == "ist11":
            ref_mean = 0.0
            ref_std = 1.0
            phase_label = "Enerji Ölçüm Hareketi"
        else:
            # Standart İstasyonlar (İst 3, 4, 5 vb.)
            if foc_pos > 40.0:
                ref_mean = 6.8
                ref_std = 1.5
                phase_label = "Tepe Kontak Tutma"
            elif foc_trq >= 0:
                ref_mean = 7.56
                ref_std = 1.65
                phase_label = "Kılavuz Ray Seyri (Yukarı)"
            else:
                ref_mean = -3.50
                ref_std = 1.20
                phase_label = "Taban Duruş / Frenleme"

        if ref_std > 0:
            live_z = (foc_trq - ref_mean) / ref_std
            z_score_text = f"{live_z:+.2f}σ"
        else:
            live_z = 0.0
            z_score_text = "0.00σ"

        if abs(live_z) > 4.5 or (foc_st_id != "ist9" and foc_trq > 22.0) or (foc_st_id == "ist9" and foc_trq > 35.0):
            status_bg = "#FEF2F2"
            status_border = "#EF4444"
            status_title_color = "#991B1B"
            status_badge = f"🔴 1. KATMAN KRİTİK SAPMA — {foc_st_meta['name']}"
            status_desc = f"{foc_st_meta['sop_target']} ekseninde aşırı mekanik direnç tespit edildi! (Ölçülen: %{foc_trq:.1f}, Ref: %{ref_mean:.1f})"
        elif abs(live_z) > 3.0:
            status_bg = "#FFFBEB"
            status_border = "#F59E0B"
            status_title_color = "#92400E"
            status_badge = f"🟡 2. KATMAN ERKEN UYARI — {foc_st_meta['name']}"
            status_desc = f"{foc_st_meta['sop_target']} ekseninde istatistiksel tork sapması tespit edildi ({phase_label})."
        else:
            status_bg = "#ECFDF5"
            status_border = "#10B981"
            status_title_color = "#065F46"
            status_badge = f"🟢 SAĞLIKLI & NORMAL ÜRETİMDE — {foc_st_meta['name']}"
            status_desc = f"{foc_st_meta['sop_target']} ekseni {phase_label} fazında nominal altın referans parametrelerinde çalışıyor. Aşınma veya sıkışma yok."

        metric_text = f"Canlı Tork: %{foc_trq:.1f} (Ref: %{ref_mean:.1f}) | Konum: {foc_pos:.1f} mm"
        state_text = f"Üretimde Aktif ({phase_label})"

    st.markdown(f"""
    <div style="background: {status_bg}; border: 2px solid {status_border}; border-left: 8px solid {status_border}; border-radius: 12px; padding: 22px; margin-bottom: 16px;">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
            <div>
                <h3 style="margin:0; font-size:1.6rem; color: {status_title_color}; font-weight:800;">
                    {status_badge}
                </h3>
                <p style="margin:6px 0 0 0; font-size:1.05rem; color: #334155;">
                    {status_desc}
                </p>
            </div>
            <div style="text-align:right;">
                <div style="font-size:2.0rem; font-weight:800; color: {status_title_color};">{z_score_text}</div>
                <div style="font-size:0.85rem; font-weight:700; color: #64748B;">Z-SCORE SAPMASI</div>
            </div>
        </div>
        <div style="display:grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin-top: 15px; padding-top: 15px; border-top: 1px solid rgba(0,0,0,0.12); font-size:1.0rem; color: #0F172A !important;">
            <div style="color: #0F172A !important;"><b style="color: #0F172A !important;">Donanım:</b> Festo EGSL-BS-45-200-3P</div>
            <div style="color: #0F172A !important;"><b style="color: #0F172A !important;">PLC Eksen Tag:</b> <code style="color: #0F172A; background:#E2E8F0; padding:2px 4px; border-radius:4px;">{foc_st_meta['tag']}</code></div>
            <div style="color: #0F172A !important;"><b style="color: #0F172A !important;">Anlık Değerler:</b> {metric_text}</div>
            <div style="color: #0F172A !important;"><b style="color: #0F172A !important;">Çalışma Modu:</b> {state_text}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    if ev is not None:
        if st.button("🟢 Durumu Sıfırla (Normal Üretime Dön)", use_container_width=True):
            st.session_state.active_event = None
            st.session_state.run_stream = False
            st.rerun()

    # ÇIKTI BÖLÜMÜ
    if st.session_state.active_event:
        ev = st.session_state.active_event

        st.markdown("---")
        st.subheader("📋 Canlı Karar ve Bakım İş Emri")

        # CANLI TOKEN STREAMING ALANI (st.chat_message + st.write_stream)
        with st.chat_message("assistant", avatar="🛠️"):
            st.write_stream(pipeline.stream_process_anomaly_event(ev))

        # CANLI MCP İZİ (JSON-RPC 2.0 İsteği & Yanıtı)
        if hasattr(pipeline, "last_mcp_trace") and pipeline.last_mcp_trace:
            with st.expander("🔌 Canlı MCP Tool Çağrısı (JSON-RPC 2.0 İzi)"):
                c_req, c_resp = st.columns(2)
                with c_req:
                    st.caption("JSON-RPC 2.0 İsteği (Client ➔ Server)")
                    st.json(pipeline.last_mcp_trace["request"])
                with c_resp:
                    st.caption(f"JSON-RPC 2.0 Yanıtı (Gecikme: {pipeline.last_mcp_trace['duration_ms']} ms)")
                    st.json(pipeline.last_mcp_trace["response"])

# =====================================================================
# SEKME 2: CANLI REDIS STREAM VERİSİ & ANALİZ (OT CANLI İZLEME)
# =====================================================================
with tab_stream:
    st.subheader("📈 Canlı Redis Stream Verisi & Analiz")
    
    col_sel, col_btn, col_info = st.columns([2, 1, 3])
    with col_sel:
        sel_stream_st = st.selectbox(
            "📊 İncelenecek Piston / İstasyon Akışı:",
            options=list(STATIONS.keys()),
            index=2,  # Varsayılan: İstasyon 5
            format_func=lambda x: STATIONS[x]["name"],
            key="tab_stream_station_selector"
        )
    target_stream_key = f"factory:{sel_stream_st}:stream"
    st_meta_stream = STATIONS[sel_stream_st]

    stream_len = 0
    if gw.redis_client:
        try:
            stream_len = gw.redis_client.xlen(target_stream_key)
        except Exception:
            stream_len = 0

    with col_btn:
        st.write("")
        if st.button("🔄 Grafiği Yenile"):
            st.rerun()
    with col_info:
        st.caption(f"Kuyruk: `{target_stream_key}`<br>Toplam **{stream_len:,} adet** canlı telemetri paketi var. (Son 500 numune dinamik çizilir)", unsafe_allow_html=True)

    if gw.redis_client and stream_len > 0:
        # Son 500 örneği seçilen istasyonun stream'inden anlık çek
        entries = gw.redis_client.xrevrange(target_stream_key, count=500)
        rows = []
        for msg_id, data in reversed(entries):
            r_dict = dict(data)
            r_dict["msg_id"] = msg_id
            rows.append(r_dict)
        df_stream = pd.DataFrame(rows)
        
        # Sayısal alanları dönüştür
        for col in ["act_pos_mm", "act_velo_mm_s", "pos_diff_um", "act_torque"]:
            if col in df_stream.columns:
                df_stream[col] = pd.to_numeric(df_stream[col], errors="coerce")

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Toplam Canlı Örnek", f"{stream_len:,}")
        if "act_pos_mm" in df_stream.columns and not df_stream["act_pos_mm"].dropna().empty:
            m2.metric("Strok Aralığı", f"{df_stream['act_pos_mm'].min():.1f} - {df_stream['act_pos_mm'].max():.1f} mm")
            m3.metric("Son Tork", f"{df_stream['act_torque'].iloc[-1]:.2f}%")
            m4.metric("Son Pozisyon", f"{df_stream['act_pos_mm'].iloc[-1]:.2f} mm")

        # 3 Katmanlı Canlı Telemetri Grafiği
        fig, axes = plt.subplots(3, 1, figsize=(12, 6), sharex=True)
        fig.patch.set_facecolor("#FFFFFF")
        
        axes[0].plot(df_stream.index, df_stream["act_pos_mm"], color="#2563EB", lw=1.2)
        axes[0].set_ylabel("Pozisyon (mm)", fontsize=9)
        axes[0].grid(True, linestyle="--", alpha=0.5)

        axes[1].plot(df_stream.index, df_stream["act_velo_mm_s"], color="#16A34A", lw=1.2)
        axes[1].set_ylabel("Hız (mm/s)", fontsize=9)
        axes[1].axhline(85, color="red", linestyle=":", label="Seyir Eşiği (+85)")
        axes[1].axhline(-85, color="red", linestyle=":", label="Seyir Eşiği (-85)")
        axes[1].legend(loc="upper right", fontsize=8)
        axes[1].grid(True, linestyle="--", alpha=0.5)

        axes[2].plot(df_stream.index, df_stream["act_torque"], color="#DC2626", lw=1.2)
        axes[2].set_ylabel("Tork (%)", fontsize=9)
        axes[2].set_xlabel("Canlı Numune İndeksi (Son 500 Örnek)", fontsize=9)
        axes[2].grid(True, linestyle="--", alpha=0.5)

        plt.tight_layout()
        st.pyplot(fig)
        plt.close(fig)

        # PyArrow LargeUtf8 Hatasını Önleyen Temiz Tablo Gösterimi
        st.markdown("##### 📄 Son Gelen 15 Canlı Telemetri Paketi (En Yeniler)")
        clean_df = df_stream.tail(15).iloc[::-1].copy()
        show_cols = [c for c in ["msg_id", "timestamp", "act_pos_mm", "act_velo_mm_s", "pos_diff_um", "act_torque", "direction", "error_code"] if c in clean_df.columns]
        clean_df = clean_df[show_cols]
        md_table = "| " + " | ".join(clean_df.columns) + " |\n"
        md_table += "| " + " | ".join(["---"] * len(clean_df.columns)) + " |\n"
        for _, row in clean_df.iterrows():
            md_table += "| " + " | ".join(str(val) for val in row.values) + " |\n"
        st.markdown(md_table)
    else:
        st.info("Henüz Redis Stream kuyruğunda canlı veri bulunmuyor. PLC Gateway akışını kontrol edin.")
