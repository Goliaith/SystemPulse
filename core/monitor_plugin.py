"""
Monitor Plugin Base Class

This is the foundation for a clean, extensible monitoring system.
All metrics (CPU, Memory, GPU, etc.) can eventually be converted into plugins.

Benefits:
- Easy to add new monitors without touching core logic
- Consistent interface for data collection + UI hints
- Supports future plugin loading from files
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class MonitorPlugin(ABC):
    """
    Base class for all monitoring plugins.
    """

    name: str = "base"
    display_name: str = "Base Monitor"
    unit: str = ""
    color: str = "#4a90e2"

    def __init__(self):
        self.last_value: Optional[Any] = None

    @abstractmethod
    def collect(self) -> Dict[str, Any]:
        """
        Collect current data.

        Should return a dictionary. Examples:
            {"value": 45.2}
            {"total": 23.5, "cores": [12, 34, 56, ...]}
            {"usage": 67, "temperature": 82}
        """
        pass

    def get_display_value(self, data: Dict[str, Any]) -> str:
        """Return a human-friendly string for the main value."""
        if "value" in data:
            return f"{data['value']}{self.unit}"
        if "total" in data:
            return f"{data['total']}{self.unit}"
        return str(data)

    def get_main_value(self, data: Dict[str, Any]) -> float:
        """Return the primary numeric value for graphs and bars."""
        if "value" in data:
            return float(data["value"])
        if "total" in data:
            return float(data["total"])
        if "usage" in data:
            return float(data["usage"])
        return 0.0

    @property
    def supports_history(self) -> bool:
        """Whether this plugin's data should be stored in history."""
        return True


# === Concrete Plugins (starting examples) ===

class CPUPlugin(MonitorPlugin):
    name = "cpu"
    display_name = "CPU"
    unit = "%"
    color = "#4a90e2"

    def collect(self) -> Dict[str, Any]:
        import psutil
        per_cpu = psutil.cpu_percent(percpu=True, interval=None)
        total = sum(per_cpu) / len(per_cpu) if per_cpu else 0
        return {
            "value": round(total, 1),
            "cores": [round(p, 1) for p in per_cpu]
        }


class MemoryPlugin(MonitorPlugin):
    name = "memory"
    display_name = "Memory"
    unit = "%"
    color = "#5cb85c"

    def collect(self) -> Dict[str, Any]:
        import psutil
        mem = psutil.virtual_memory()
        return {
            "value": round(mem.percent, 1),
            "used_gb": round(mem.used / (1024**3), 2),
            "total_gb": round(mem.total / (1024**3), 2)
        }


class DiskPlugin(MonitorPlugin):
    """
    Disk I/O + partition usage plugin.

    Returns a dict compatible with the legacy _get_disk() shape so the UI
    can consume it without changes during the transition.
    """
    name = "disk"
    display_name = "Disk"
    unit = "%"
    color = "#f0ad4e"

    def __init__(self):
        super().__init__()
        self._prev_disk_counters = None
        self._prev_disk_time = None
        self.total_read_bytes = 0
        self.total_write_bytes = 0

    def collect(self) -> Dict[str, Any]:
        import psutil
        import time

        result = {
            "primary": None,
            "others": [],
            "read_mb_s": 0.0,
            "write_mb_s": 0.0,
            "total_read_mb": 0.0,
            "total_write_mb": 0.0,
            "read_count": 0,
            "write_count": 0,
        }

        try:
            # === Disk I/O speeds (system-wide) ===
            current_io = psutil.disk_io_counters()
            now = time.time()

            if current_io is not None:
                if self._prev_disk_counters is None:
                    self._prev_disk_counters = current_io
                    self._prev_disk_time = now
                else:
                    elapsed = now - self._prev_disk_time
                    if elapsed < 0.5:
                        elapsed = 0.5

                    read_speed = (current_io.read_bytes - self._prev_disk_counters.read_bytes) / elapsed / (1024 * 1024)
                    write_speed = (current_io.write_bytes - self._prev_disk_counters.write_bytes) / elapsed / (1024 * 1024)

                    # Accumulate totals
                    self.total_read_bytes += (current_io.read_bytes - self._prev_disk_counters.read_bytes)
                    self.total_write_bytes += (current_io.write_bytes - self._prev_disk_counters.write_bytes)

                    result["read_mb_s"] = round(max(read_speed, 0), 1)
                    result["write_mb_s"] = round(max(write_speed, 0), 1)
                    result["total_read_mb"] = round(self.total_read_bytes / (1024 * 1024), 1)
                    result["total_write_mb"] = round(self.total_write_bytes / (1024 * 1024), 1)
                    result["read_count"] = current_io.read_count
                    result["write_count"] = current_io.write_count

                    self._prev_disk_counters = current_io
                    self._prev_disk_time = now

            # === Drive usage (partitions) ===
            partitions = psutil.disk_partitions(all=False)
            drives = []

            for part in partitions:
                if 'cdrom' in part.opts.lower() or part.fstype == '':
                    continue
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    mount = part.mountpoint.rstrip("\\").rstrip("/")
                    if not mount:
                        mount = part.device

                    drives.append({
                        "mountpoint": mount,
                        "usage_percent": round(usage.percent, 1),
                        "used_gb": round(usage.used / (1024 ** 3), 1),
                        "total_gb": round(usage.total / (1024 ** 3), 1),
                    })
                except Exception:
                    continue

            if drives:
                primary = None
                for d in drives:
                    mp = d["mountpoint"].upper()
                    if mp.startswith("C:") or mp == "/":
                        primary = d
                        break
                if primary is None:
                    primary = drives[0]

                others = [d for d in drives if d != primary]
                result["primary"] = primary
                result["others"] = others

        except Exception:
            pass

        return result


class NetworkPlugin(MonitorPlugin):
    """
    Network I/O rates + totals plugin.

    Returns shape compatible with the legacy _get_network().
    """
    name = "network"
    display_name = "Network"
    unit = "KB/s"
    color = "#d9534f"

    def __init__(self):
        super().__init__()
        self._prev_net_counters = None
        self._prev_net_time = None
        self.total_uploaded_bytes = 0
        self.total_downloaded_bytes = 0

    def collect(self) -> Dict[str, Any]:
        import psutil
        import time

        try:
            current = psutil.net_io_counters()
            now = time.time()

            if self._prev_net_counters is None:
                self._prev_net_counters = current
                self._prev_net_time = now
                return {
                    "upload_kbps": 0.0,
                    "download_kbps": 0.0,
                    "total_uploaded_mb": 0.0,
                    "total_downloaded_mb": 0.0,
                    "packets_sent": 0,
                    "packets_recv": 0,
                    "errin": 0,
                    "errout": 0,
                    "dropin": 0,
                    "dropout": 0,
                }

            elapsed = now - self._prev_net_time
            if elapsed < 0.5:
                elapsed = 0.5

            upload = (current.bytes_sent - self._prev_net_counters.bytes_sent) / elapsed
            download = (current.bytes_recv - self._prev_net_counters.bytes_recv) / elapsed

            # Accumulate totals
            self.total_uploaded_bytes += (current.bytes_sent - self._prev_net_counters.bytes_sent)
            self.total_downloaded_bytes += (current.bytes_recv - self._prev_net_counters.bytes_recv)

            self._prev_net_counters = current
            self._prev_net_time = now

            return {
                "upload_kbps": round(upload / 1024, 1),
                "download_kbps": round(download / 1024, 1),
                "total_uploaded_mb": round(self.total_uploaded_bytes / (1024 * 1024), 1),
                "total_downloaded_mb": round(self.total_downloaded_bytes / (1024 * 1024), 1),
                "packets_sent": current.packets_sent,
                "packets_recv": current.packets_recv,
                "errin": current.errin,
                "errout": current.errout,
                "dropin": current.dropin,
                "dropout": current.dropout,
            }
        except Exception as e:
            return {"error": str(e)}
