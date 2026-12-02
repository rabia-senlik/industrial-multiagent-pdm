"""
plc_gateway.py
==============
Festo 7-İstasyon Test Hattı (İstasyon 3..9) Beckhoff ADS ➔ Redis Streams Gateway
- PLC: Beckhoff TwinCAT 3 (configured via .env: PLC_IP / PLC_AMS_NET_ID)
- 7 Piston / Eksen:
    * İstasyon 3: AXES.Ist3DirencOlcum
    * İstasyon 4: AXES.Ist4ACYukGe
    * İstasyon 5: AXES.Ist5DCYukGe
    * İstasyon 6: AXES.Ist6KonOlcum
    * İstasyon 7: AXES.Ist7KonDayTest
    * İstasyon 8: AXES.Ist8StdFonkTest
    * İstasyon 9: AXES.Ist9MiniFonkTest
- Redis Streams: "factory:ist<N>:stream" & "factory:istasyon5:stream"
- Redis Summary: "factory:live_stations_summary" (Andon Paneli için)
- 100% Salt Okunur (Read-Only)
"""
import os
import time
import socket
import json
import logging
import threading
import http.server
import socketserver
from datetime import datetime
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

try:
    import pyads
    PYADS_AVAILABLE = True
except ImportError:
    PYADS_AVAILABLE = False

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("PLCGateway")

CONFIG = {
    "plc": {
        "ams_net_id": os.getenv("PLC_AMS_NET_ID", "0.0.0.0.1.1"),
        "ip": os.getenv("PLC_IP", "127.0.0.1"),
        "port": int(os.getenv("PLC_PORT", "851")),
        "timeout_ms": 1000
    },
    "redis": {
        "host": os.getenv("REDIS_HOST", "localhost"),
        "port": int(os.getenv("REDIS_PORT", "6379")),
        "stream_key": "factory:istasyon5:stream",
        "max_stream_len": 10000
    },
    "sample_interval_sec": 0.100  # 100 ms (10 Hz)
}

STATIONS = {
    "ist3": {"name": "İstasyon 3 (Direnç Ölçüm)", "tag": "AXES.Ist3DirencOlcum", "sop_target": "Direnç Ölçüm Pistonu"},
    "ist4": {"name": "İstasyon 4 (AC Yük Geçiş)", "tag": "AXES.Ist4ACYukGe", "sop_target": "AC Yük Geçiş Pistonu"},
    "ist5": {"name": "İstasyon 5 (DC Yük Geçiş)", "tag": "AXES.Ist5DCYukGe", "sop_target": "DC Yük Geçiş Pistonu"},
    "ist6": {"name": "İstasyon 6 (Kontak Ölçüm)", "tag": "AXES.Ist6KonOlcum", "sop_target": "Kontak Ölçüm Pistonu"},
    "ist7": {"name": "İstasyon 7 (Kontak Dayanım Test)", "tag": "AXES.Ist7KonDayTest", "sop_target": "Kontak Dayanım Pistonu"},
    "ist8": {"name": "İstasyon 8 (Std Fonk Test)", "tag": "AXES.Ist8StdFonkTest", "sop_target": "Standart Fonksiyon Pistonu"},
    "ist9": {"name": "İstasyon 9 (Mini Fonk Test)", "tag": "AXES.Ist9MiniFonkTest", "sop_target": "Mini Fonksiyon Pistonu"},
    "ist11": {"name": "İstasyon 11 (Enerji Ölçüm)", "tag": "AXES.Ist11EnerjiOlcum", "sop_target": "Enerji Ölçüm Pistonu"},
}

class IndustrialPLCGateway:
    def __init__(self, config: dict = CONFIG):
        self.config = config
        self.plc: Optional[pyads.Connection] = None
        self.redis_client: Optional[redis.Redis] = None
        self._init_redis()

    def _init_redis(self):
        if not REDIS_AVAILABLE:
            logger.error("❌ 'redis-py' paketi kurulu değil!")
            return

        try:
            self.redis_client = redis.Redis(
                host=self.config["redis"]["host"],
                port=self.config["redis"]["port"],
                socket_connect_timeout=2,
                decode_responses=True
            )
            self.redis_client.ping()
            logger.info("🟢 Docker Redis Stream bağlantısı AKTİF (localhost:6379).")
        except Exception as e:
            logger.warning(f"⚠️ Redis bağlantı uyarısı: {e}")
            self.redis_client = None

    def is_plc_online(self) -> bool:
        """PLC'nin fiziksel olarak ağda olup olmadığını mikrosaniyede kontrol eder."""
        ip = self.config["plc"]["ip"]
        port = 48898  # ADS port
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.15)
            res = s.connect_ex((ip, port))
            s.close()
            return res == 0
        except Exception:
            return False

    def connect_plc(self) -> bool:
        if not PYADS_AVAILABLE:
            return False

        if not self.is_plc_online():
            self.plc = None
            return False

        try:
            cfg = self.config["plc"]
            self.plc = pyads.Connection(cfg["ams_net_id"], cfg["port"], cfg["ip"])
            self.plc.open()
            return True
        except Exception as e:
            logger.warning(f"PLC ADS açılış hatası: {e}")
            self.plc = None
            return False

    def read_axis_sample(self, tag_base: str) -> Optional[Dict[str, Any]]:
        """Herhangi bir eksenin 6 durum parametresini Salt Okunur (Read-Only) olarak okur."""
        if not self.plc:
            if not self.connect_plc():
                return None

        try:
            pos = self.plc.read_by_name(f"{tag_base}.NcToPlc.ActPos", pyads.PLCTYPE_LREAL)
            velo = self.plc.read_by_name(f"{tag_base}.NcToPlc.ActVelo", pyads.PLCTYPE_LREAL)
            p_diff = self.plc.read_by_name(f"{tag_base}.NcToPlc.PosDiff", pyads.PLCTYPE_LREAL)
            trq = self.plc.read_by_name(f"{tag_base}.NcToPlc.ActTorque", pyads.PLCTYPE_LREAL)
            err = self.plc.read_by_name(f"{tag_base}.NcToPlc.ErrorCode", pyads.PLCTYPE_UDINT)
            sdw = self.plc.read_by_name(f"{tag_base}.NcToPlc.StateDWord", pyads.PLCTYPE_DWORD)

            # Eksi sıfır (-0.0) ve sıfıra yakın floating point temizliği
            pos = 0.0 if abs(pos) < 0.001 else pos
            velo = 0.0 if abs(velo) < 0.001 else velo
            trq = 0.0 if abs(trq) < 0.001 else trq

            b_moving = bool(sdw & (1 << 5)) or (abs(velo) > 0.5)
            direction = "UP" if (b_moving and velo > 0) else ("DOWN" if (b_moving and velo < 0) else "STANDSTILL")

            return {
                "timestamp": datetime.now().isoformat(),
                "act_pos_mm": round(pos, 4),
                "act_velo_mm_s": round(velo, 4),
                "pos_diff_um": round(p_diff * 1000.0, 3),
                "act_torque": round(trq, 3),
                "error_code": int(err),
                "state_dword_hex": hex(sdw),
                "b_moving": str(b_moving),
                "direction": direction
            }
        except Exception as e:
            logger.debug(f"{tag_base} okuma hatası: {e}")
            self.plc = None
            return None

    def read_station5_sample(self) -> Optional[Dict[str, Any]]:
        """Geriye dönük uyumluluk için İstasyon 5'i okur."""
        return self.read_axis_sample(STATIONS["ist5"]["tag"])

    def read_all_stations(self) -> Dict[str, Dict[str, Any]]:
        """7 istasyonun tamamından tek seferde numune toplar."""
        samples = {}
        for st_id, info in STATIONS.items():
            s = self.read_axis_sample(info["tag"])
            if s:
                s["station_id"] = st_id
                s["station_name"] = info["name"]
                samples[st_id] = s

        # Döner Tablayı da izle (Hattın genel üretim döngüsünü anlamak için)
        if self.plc:
            try:
                dt_pos = self.plc.read_by_name("AXES.DonerTabla.NcToPlc.ActPos", pyads.PLCTYPE_LREAL)
                dt_velo = self.plc.read_by_name("AXES.DonerTabla.NcToPlc.ActVelo", pyads.PLCTYPE_LREAL)
                samples["doner_tabla"] = {
                    "station_id": "doner_tabla",
                    "station_name": "Döner Tabla",
                    "act_pos_mm": round(dt_pos, 2),
                    "act_velo_mm_s": round(dt_velo, 2),
                    "b_moving": str(abs(dt_velo) > 0.5),
                    "direction": "ROTATING" if abs(dt_velo) > 0.5 else "STANDSTILL",
                    "timestamp": datetime.now().isoformat()
                }
            except Exception:
                pass

        return samples

    def publish_to_redis(self, sample: Dict[str, Any], stream_key: Optional[str] = None) -> Optional[str]:
        """Tek bir numuneyi belirtilen veya varsayılan Redis Stream'e yazar."""
        if not self.redis_client:
            self._init_redis()
            if not self.redis_client:
                return None

        try:
            key = stream_key or self.config["redis"]["stream_key"]
            maxlen = self.config["redis"]["max_stream_len"]
            msg_id = self.redis_client.xadd(key, sample, maxlen=maxlen)
            return msg_id
        except Exception as e:
            logger.error(f"Redis Stream XADD hatası ({stream_key}): {e}")
            return None

    def publish_all_stations(self, all_samples: Dict[str, Dict[str, Any]]) -> int:
        """7 istasyonun verilerini kendi stream'lerine ve özet anahtarına yazar."""
        if not self.redis_client or not all_samples:
            return 0

        count = 0
        maxlen = self.config["redis"]["max_stream_len"]
        summary = {}

        any_moving_now = False
        for s_k, s_val in all_samples.items():
            velo_val = abs(float(s_val.get("act_velo_mm_s", 0.0)))
            if velo_val > 0.5 or s_val.get("direction") in ["UP", "DOWN", "ROTATING"]:
                any_moving_now = True
                break

        now_sec = time.time()
        if any_moving_now or not hasattr(self, "last_motion_time"):
            if any_moving_now:
                self.last_motion_time = now_sec

        # 15 saniyelik endüstriyel hareket hafızası (Döner tabla ile pistonlar arası duraklamalarda 'Durgun'a düşmemesi için)
        last_t = getattr(self, "last_motion_time", 0)
        is_running = (now_sec - last_t) < 15.0
        line_status = "RUNNING" if is_running else "STANDSTILL"

        if not hasattr(self, "station_last_motion"):
            self.station_last_motion = {}

        try:
            self.redis_client.set("factory:line_operational_status", line_status)
        except Exception:
            pass

        for st_id, sample in all_samples.items():
            if st_id not in STATIONS:
                continue

            # İstasyon bazlı hareket takibi (Son 12 saniyede hareket etti mi?)
            velo_val = abs(float(sample.get("act_velo_mm_s", 0.0)))
            pos_val = float(sample.get("act_pos_mm", 0.0))
            is_moving_now = (velo_val > 0.5) or (pos_val > 1.0) or (sample.get("direction") in ["UP", "DOWN"])
            if is_moving_now:
                self.station_last_motion[st_id] = now_sec

            is_cycling = (now_sec - self.station_last_motion.get(st_id, 0)) < 12.0
            sample["is_cycling"] = str(is_cycling)
            sample["operational_state"] = "CYCLING" if is_cycling else "STANDSTILL"

            # 1. Kendi özel stream'ine yaz (Örn: factory:ist3:stream)
            key = f"factory:{st_id}:stream"
            try:
                self.redis_client.xadd(key, sample, maxlen=maxlen)
                count += 1
            except Exception as e:
                logger.error(f"Stream yazma hatası ({key}): {e}")

            # 2. İstasyon 5 için geriye dönük uyumlu genel stream'e de yaz
            if st_id == "ist5":
                try:
                    self.redis_client.xadd("factory:istasyon5:stream", sample, maxlen=maxlen)
                except Exception:
                    pass

            # 3. Canlı özet verisi (Andon paneli için)
            summary[st_id] = {
                "name": STATIONS[st_id]["name"],
                "act_pos_mm": sample.get("act_pos_mm", 0.0),
                "act_velo_mm_s": sample.get("act_velo_mm_s", 0.0),
                "act_torque": sample.get("act_torque", 0.0),
                "pos_diff_um": sample.get("pos_diff_um", 0.0),
                "error_code": sample.get("error_code", 0),
                "direction": sample.get("direction", "STANDSTILL"),
                "is_cycling": is_cycling,
                "operational_state": "CYCLING" if is_cycling else "STANDSTILL",
                "timestamp": sample.get("timestamp", "")
            }

        # Andon Paneli için tek bir Redis string anahtarına kaydet
        try:
            self.redis_client.set("factory:live_stations_summary", json.dumps(summary))
        except Exception as e:
            logger.error(f"Andon özeti yazma hatası: {e}")

        return count

    def run_continuous(self, interval_sec: float = 0.1):
        """7 istasyonun tamamını sürekli okuyup Redis Streams'e basan endüstriyel döngü."""
        logger.info(f"🚀 7-İstasyon Test Hattı canlı akışı başladı (Periyot: {interval_sec*1000:.0f} ms)...")
        print("=" * 70)
        print("🚀 [7-İSTASYON CANLI AKIŞ] Beckhoff TwinCAT ➔ Redis Streams")
        print("İstasyonlar: İstasyon 3, 4, 5, 6, 7, 8, 9 (100% Salt Okunur)")
        print("=" * 70)
        
        cycle = 0
        while True:
            try:
                samples = self.read_all_stations()
                if samples:
                    written = self.publish_all_stations(samples)
                    cycle += 1
                    if cycle % 20 == 0:
                        ist5_s = samples.get("ist5", {})
                        print(f"📡 7 İstasyon Aktif -> İst5 Tork: %{ist5_s.get('act_torque', 0.0)}, Pos: {ist5_s.get('act_pos_mm', 0.0)} mm | Toplam {written} stream paketi yazıldı.")
                time.sleep(interval_sec)
            except KeyboardInterrupt:
                print("\n⏹️ Canlı akış durduruldu.")
                break
            except Exception as e:
                logger.error(f"Döngü hatası: {e}")
                time.sleep(1)

class LiveTelemetryAPI(http.server.BaseHTTPRequestHandler):
    """Tarayıcıdaki JavaScript için 0-gecikmeli, CORS destekli canlı telemetri JSON API'si."""
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.end_headers()
        
        try:
            r = redis.Redis(host=CONFIG["redis"]["host"], port=CONFIG["redis"]["port"], decode_responses=True)
            sum_data = json.loads(r.get('factory:live_stations_summary') or '{}')
            line_op = r.get('factory:line_operational_status') or 'STANDSTILL'
        except Exception:
            sum_data = {}
            line_op = 'STANDSTILL'
            
        payload = {
            'line_op': line_op,
            'stations': sum_data,
            'timestamp': time.time()
        }
        self.wfile.write(json.dumps(payload).encode('utf-8'))
        
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.end_headers()

    def log_message(self, format, *args):
        pass  # Konsolu meşgul etme

def start_telemetry_http_server(port: int = 8506):
    try:
        class ReusableTCPServer(socketserver.ThreadingTCPServer):
            allow_reuse_address = True

        server = ReusableTCPServer(('0.0.0.0', port), LiveTelemetryAPI)
        logger.info(f"🟢 Canlı Telemetri HTTP API (Port {port}) başlatıldı.")
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        return server
    except Exception as e:
        logger.warning(f"Telemetri HTTP sunucu hatası ({port}): {e}")
        return None

if __name__ == "__main__":
    start_telemetry_http_server(8506)
    gw = IndustrialPLCGateway()
    print("PLC Online?", gw.is_plc_online())
    gw.run_continuous(interval_sec=0.1)
