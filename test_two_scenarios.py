from festo_pipeline import FestoProductionPipeline

pipeline = FestoProductionPipeline()

# 1. Test Ray Kirlenmesi
event_cleaning = {
    "event_id": "TEST-CLEANING",
    "station": {
        "id": "IST-5",
        "name": "İstasyon 5 - DC Yük Geçiş Ekseni",
        "hardware_model": "Festo EGSL-BS-45-200-3P",
        "orientation": "VERTICAL_Z"
    },
    "anomaly_diagnosis": {
        "fault_code": "KILAVUZ_RAY_KIRLENMESI",
        "phase": "UP_CRUISE",
        "position_range_mm": "0.0 - 46.0",
        "metric": "act_torque_pct",
        "baseline_mean": 7.56,
        "baseline_std": 1.65,
        "observed_mean": 14.20,
        "z_score": 4.02,
        "consecutive_cycles": 3
    }
}

print("="*60)
print("TEST 1: KILAVUZ_RAY_KIRLENMESI")
print("="*60)
res1 = pipeline.process_anomaly_event_sync(event_cleaning)
print("Eşleşen Kaynaklar:", res1["matched_sources"])
print("Çıktı:\n", res1["work_order"])

# 2. Test Lokal Kasıntı
event_kasinti = {
    "event_id": "TEST-KASINTI",
    "station": {
        "id": "IST-5",
        "name": "İstasyon 5 - DC Yük Geçiş Ekseni",
        "hardware_model": "Festo EGSL-BS-45-200-3P",
        "orientation": "VERTICAL_Z"
    },
    "anomaly_diagnosis": {
        "fault_code": "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI",
        "phase": "UP_CRUISE",
        "position_range_mm": "15.0 - 20.0",
        "metric": "act_torque_pct",
        "baseline_mean": 7.00,
        "baseline_std": 0.85,
        "observed_mean": 11.45,
        "z_score": 5.23,
        "consecutive_cycles": 4
    }
}

print("\n" + "="*60)
print("TEST 2: LOKAL_KASINTI_VE_EKSEN_KACIKLIGI")
print("="*60)
res2 = pipeline.process_anomaly_event_sync(event_kasinti)
print("Eşleşen Kaynaklar:", res2["matched_sources"])
print("Çıktı:\n", res2["work_order"])
