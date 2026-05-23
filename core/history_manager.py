"""
HistoryManager - Persistent, efficient metric storage using SQLite.

Design goals:
- Keep high-resolution data for recent history (configurable, default 10 days)
- Low storage footprint
- Fast queries for graphs
- Thread-safe
- No external dependencies (uses only stdlib sqlite3)
"""

import sqlite3
import json
import time
import threading
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional


class HistoryManager:
    """
    Manages long-term storage of system metrics.
    
    Retention strategy (Option A):
    - Raw high-resolution samples kept for `raw_retention_days` (default 10)
    - Older data can be aggregated later (future enhancement)
    """

    def __init__(self, db_path: Optional[str] = None, raw_retention_days: int = 10):
        if db_path is None:
            # Store in user's AppData for Windows
            appdata = Path.home() / "AppData" / "Roaming" / "SystemPulse"
            appdata.mkdir(parents=True, exist_ok=True)
            db_path = str(appdata / "history.db")

        self.db_path = db_path
        self.raw_retention_days = raw_retention_days
        self._lock = threading.Lock()
        self._conn = None  # Persistent connection for in-memory support
        self._last_prune_time = 0

        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        """Get a connection. Reuse for :memory: databases."""
        if self.db_path == ":memory:":
            if self._conn is None:
                self._conn = sqlite3.connect(self.db_path, timeout=10, check_same_thread=False)
                self._conn.row_factory = sqlite3.Row
            return self._conn
        else:
            conn = sqlite3.connect(self.db_path, timeout=10)
            conn.row_factory = sqlite3.Row
            return conn

    def _init_database(self):
        """Create tables and indexes if they don't exist."""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp INTEGER NOT NULL,
                metric TEXT NOT NULL,
                value REAL,
                metadata TEXT
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_metrics_timestamp 
            ON metrics(timestamp)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_metrics_metric_timestamp 
            ON metrics(metric, timestamp)
        """)

        if self.db_path != ":memory:":
            conn.commit()
        else:
            # For in-memory, we commit on the persistent connection
            conn.commit()

    def record(self, metrics: Dict[str, Any], timestamp: Optional[float] = None):
        """
        Record a snapshot of metrics.

        Args:
            metrics: Dictionary of metric data. Examples:
                {"cpu_total": 23.5, "memory_used": 67.2}
                {"temperature_cpu": 72.0, "metadata": {"cores": [...]}}
            timestamp: Unix timestamp. Defaults to now.
        """
        if timestamp is None:
            timestamp = time.time()

        ts = int(timestamp)

        rows = []

        for key, value in metrics.items():
            if isinstance(value, dict):
                # Complex metric (e.g. per-core CPU, multiple temperatures)
                rows.append((ts, key, None, json.dumps(value)))
            elif isinstance(value, (list, tuple)):
                rows.append((ts, key, None, json.dumps(list(value))))
            else:
                try:
                    val = float(value) if value is not None else None
                    rows.append((ts, key, val, None))
                except (TypeError, ValueError):
                    # Skip unserializable values
                    continue

        if not rows:
            return

        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.executemany(
                    "INSERT INTO metrics (timestamp, metric, value, metadata) VALUES (?, ?, ?, ?)",
                    rows
                )
                conn.commit()

    def get_series(self, metric: str, start_time: float, end_time: float, 
                   max_points: int = 500) -> List[Tuple[float, float]]:
        """
        Retrieve time series data for a metric.

        Automatically downsamples if there are too many points.
        """
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute("""
                    SELECT timestamp, value, metadata 
                    FROM metrics 
                    WHERE metric = ? AND timestamp BETWEEN ? AND ?
                    ORDER BY timestamp ASC
                """, (metric, int(start_time), int(end_time)))

                rows = cursor.fetchall()

        if not rows:
            return []

        # Convert to list of (timestamp, value)
        data = []
        for row in rows:
            ts = row["timestamp"]
            if row["value"] is not None:
                data.append((float(ts), float(row["value"])))
            elif row["metadata"]:
                # For complex metrics, we currently just skip or take first value
                # Future: support proper extraction
                try:
                    meta = json.loads(row["metadata"])
                    if isinstance(meta, dict) and "total" in meta:
                        data.append((float(ts), float(meta["total"])))
                except Exception:
                    pass

        # Downsample if needed (simple bucket averaging)
        if len(data) > max_points:
            data = self._downsample(data, max_points)

        return data

    def _downsample(self, data: List[Tuple[float, float]], target: int) -> List[Tuple[float, float]]:
        """Simple bucket-based downsampling."""
        if len(data) <= target:
            return data

        bucket_size = len(data) // target
        result = []

        for i in range(0, len(data), bucket_size):
            bucket = data[i:i + bucket_size]
            if bucket:
                avg_time = sum(d[0] for d in bucket) / len(bucket)
                avg_value = sum(d[1] for d in bucket) / len(bucket)
                result.append((avg_time, avg_value))

        return result

    def prune_old_data(self):
        """
        Smart pruning:
        - Delete raw data older than raw_retention_days
        - (Future) Could aggregate into hourly/daily buckets before deletion
        """
        cutoff = int(time.time() - (self.raw_retention_days * 86400))

        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM metrics WHERE timestamp < ?", (cutoff,))
                deleted = cursor.rowcount
                conn.commit()

        # Pruning happens silently in production (no console spam in packaged app)
        # if deleted > 0:
        #     print(f"[HistoryManager] Pruned {deleted} old metric records.")

    def record_stats(self, stats: dict):
        """Build a compact history snapshot from raw stats and record it.

        Also performs periodic pruning (once per 24h) to keep the DB small.
        This logic used to live on SystemPulseWindow.
        """
        try:
            cpu_val = stats["cpu"].get("total_percent", 0)
            mem = stats["memory"]
            disk = stats["disk"]
            net = stats["network"]

            snapshot = {
                "cpu": cpu_val,
                "memory": mem.get("percent", 0),
                "disk_read_mb_s": disk.get("read_mb_s", 0),
                "disk_write_mb_s": disk.get("write_mb_s", 0),
                "net_upload_kbps": net.get("upload_kbps", 0),
                "net_download_kbps": net.get("download_kbps", 0),
            }

            gpu = stats.get("gpu", {})
            if gpu.get("usage") is not None:
                snapshot["gpu"] = gpu.get("usage", 0)

            temps = stats.get("temperatures", {})
            if temps:
                snapshot["temperatures"] = temps

            self.record(snapshot)

            # Periodic pruning (once a day)
            now = time.time()
            if now - self._last_prune_time > 86400:
                self.prune_old_data()
                self._last_prune_time = now

        except Exception:
            # Never let history recording crash the main loop
            pass

    def get_available_metrics(self) -> List[str]:
        """Return list of all metric names ever recorded."""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT metric FROM metrics ORDER BY metric")
                return [row[0] for row in cursor.fetchall()]

    def get_last_value(self, metric: str) -> Optional[float]:
        """Get the most recent recorded value for a metric."""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT value FROM metrics 
                    WHERE metric = ? AND value IS NOT NULL
                    ORDER BY timestamp DESC 
                    LIMIT 1
                """, (metric,))
                row = cursor.fetchone()
                return float(row[0]) if row else None

    def get_recent(self, metric: str, minutes: int = 60) -> List[Tuple[float, float]]:
        """Convenience method to get recent data for a metric."""
        end = time.time()
        start = end - (minutes * 60)
        return self.get_series(metric, start, end, max_points=300)

    def get_aggregated_series(self, metric: str, start_time: float, end_time: float,
                              bucket_seconds: int = 300) -> List[Tuple[float, float]]:
        """
        Returns time-bucketed (averaged) data.
        Useful for long-term graphs.
        """
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                # Simple bucketing using timestamp arithmetic
                cursor.execute("""
                    SELECT 
                        (timestamp / ?) * ? as bucket,
                        AVG(value) as avg_value
                    FROM metrics 
                    WHERE metric = ? AND timestamp BETWEEN ? AND ? AND value IS NOT NULL
                    GROUP BY bucket
                    ORDER BY bucket ASC
                """, (bucket_seconds, bucket_seconds, metric, int(start_time), int(end_time)))

                rows = cursor.fetchall()

        return [(float(r["bucket"]), float(r["avg_value"])) for r in rows if r["avg_value"] is not None]

    def close(self):
        """Cleanup (currently a no-op as connections are short-lived)."""
        pass


# Singleton-style accessor (convenient for the app)
_history_manager: Optional[HistoryManager] = None

def get_history_manager() -> HistoryManager:
    """Get the global HistoryManager instance (created on first use)."""
    global _history_manager
    if _history_manager is None:
        _history_manager = HistoryManager()
    return _history_manager
