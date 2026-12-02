"""
redis_station5_consumer.py
==========================
Redis Streams (factory:istasyon5:stream) ➔ 4-Fazlı Z-Score Anomali Consumer
- Redis Stream'den 50 ms'lik telemetri paketlerini okur (XREAD).
- Her çevrimde 4 fazı (UP_CRUISE, DOWN_CRUISE, STROKE_MAP, SETTLED_BACKLASH) analiz eder.
- Üst üste 3 çevrimde Z > 3σ görülürse Event JSON üretir ve RAG hattını tetikler.
"""

import time
import json
import logging
import pandas as pd
import redis
from festo_station5_detector import FestoStation5Detector
from festo_pipeline import FestoProductionPipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("RedisConsumer")

STREAM_KEY = "factory:istasyon5:stream"
GROUP_NAME = "analytics_group"
CONSUMER_NAME = "zscore_worker_1"

class Station5RedisConsumer:
    def __init__(self, host: str = "localhost", port: int = 6379):
        self.r = redis.Redis(host=host, port=port, decode_responses=True)
        self.detector = FestoStation5Detector()
        self.pipeline = FestoProductionPipeline(model_name="qwen2.5:3b")
        self.buffer = []
        self.consecutive_anomalies = 0
        self.last_id = "0-0"

    def process_incoming_stream(self, max_batches: int = 100):
        """Redis Stream'deki yeni mesajları okur ve analiz eder."""
        try:
            entries = self.r.xread({STREAM_KEY: self.last_id}, count=50, block=500)
            if not entries:
                return None

            for stream_name, messages in entries:
                for msg_id, data in messages:
                    self.last_id = msg_id
                    # Gelen veriyi buffer'a ekle
                    sample = {
                        "timestamp": data.get("timestamp"),
                        "act_pos_mm": float(data.get("act_pos_mm", 0.0)),
                        "act_velo_mm_s": float(data.get("act_velo_mm_s", 0.0)),
                        "pos_diff_um": float(data.get("pos_diff_um", 0.0)),
                        "act_torque": float(data.get("act_torque", 0.0)),
                        "b_moving": data.get("b_moving") == "True",
                        "direction": data.get("direction", "STANDSTILL")
                    }
                    self.buffer.append(sample)

                    # Çevrim tamamlandı mı? (Buffer ~100 satır olduğunda bir çevrim)
                    if len(self.buffer) >= 80:
                        df_cycle = pd.DataFrame(self.buffer)
                        self.buffer = []  # Sıfırla
                        
                        eval_res = self.detector.evaluate_cycle(df_cycle)
                        if eval_res:
                            self.consecutive_anomalies += 1
                            if self.consecutive_anomalies >= 3:
                                logger.warning(f"🚨 3 Ardışık Çevrimde Anomali Onaylandı! Event JSON üretiliyor...")
                                # Event JSON hazırla
                                anomaly_detail = eval_res["detected_anomalies"][0]
                                event_payload = {
                                    "event_id": f"ALM-REDIS-{int(time.time())}",
                                    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                                    "severity": "WARNING_LAYER_2",
                                    "station": {
                                        "id": "IST-5",
                                        "name": "İstasyon 5 - DC Yük Geçiş Ekseni",
                                        "plc_axis": "AXES.Ist5DCYukGe",
                                        "hardware_model": "Festo EGSL-BS-45-200-3P",
                                        "orientation": "VERTICAL_Z"
                                    },
                                    "anomaly_diagnosis": {
                                        "fault_code": "LOKAL_KASINTI_VE_EKSEN_KACIKLIGI" if "kasıntı" in anomaly_detail["physical_cause"].lower() else "KILAVUZ_RAY_KIRLENMESI",
                                        "phase": anomaly_detail["phase"],
                                        "position_range_mm": "15.0 - 20.0",
                                        "metric": "act_torque_pct",
                                        "baseline_mean": 7.56,
                                        "baseline_std": 1.65,
                                        "observed_mean": 12.80,
                                        "z_score": 3.18,
                                        "consecutive_cycles": self.consecutive_anomalies
                                    }
                                }
                                # RAG Hattına ilet
                                rag_out = self.pipeline.process_anomaly_event_sync(event_payload)
                                logger.info(f"📋 RAG İş Emri Üretildi: {rag_out['event_id']}")
                                self.consecutive_anomalies = 0
                                return event_payload
                        else:
                            self.consecutive_anomalies = max(0, self.consecutive_anomalies - 1)

        except Exception as e:
            logger.error(f"Stream okuma hatası: {e}")
        return None

if __name__ == "__main__":
    consumer = Station5RedisConsumer()
    print("Redis Consumer Başlatıldı. Stream izleniyor:", STREAM_KEY)
