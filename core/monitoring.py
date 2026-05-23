import psutil
import time
from typing import Dict, Any
import platform

from core.monitor_plugin import CPUPlugin, MemoryPlugin, DiskPlugin, NetworkPlugin

class SystemMonitor:
    def __init__(self, update_interval: float = 1.0):
        self.update_interval = update_interval
        self._prev_net_counters = None
        self._prev_net_time = None
        self._prev_disk_counters = None
        self._prev_disk_time = None

        # Cumulative totals (since app start)
        self.total_uploaded_bytes = 0
        self.total_downloaded_bytes = 0
        self.total_disk_read_bytes = 0
        self.total_disk_write_bytes = 0

        # Throttling for expensive WMI calls (temperatures + GPU)
        self._update_count = 0
        self._last_temps = {}
        self._last_gpu = {}

        # Plugin instances (new architecture)
        self.cpu_plugin = CPUPlugin()
        self.memory_plugin = MemoryPlugin()
        self.disk_plugin = DiskPlugin()
        self.network_plugin = NetworkPlugin()

    def get_stats(self) -> Dict[str, Any]:
        self._update_count += 1

        # Expensive WMI sensors (temperatures, GPU via LibreHardwareMonitor) are throttled.
        # We still return the last known values on skipped cycles. This dramatically reduces CPU.
        do_heavy = (self._update_count % 3 == 0) or not self._last_temps

        temps = self._get_temperatures() if do_heavy else self._last_temps
        gpu = self._get_gpu() if do_heavy else self._last_gpu

        if do_heavy:
            self._last_temps = temps
            self._last_gpu = gpu

        cpu_data = self.cpu_plugin.collect()
        memory_data = self.memory_plugin.collect()
        disk_data = self.disk_plugin.collect()
        network_data = self.network_plugin.collect()

        stats = {
            "cpu": self._get_cpu(),  # Keep old for compatibility during transition
            "memory": self._get_memory(),
            "disk": self._get_disk(),           # Legacy (will be removed later)
            "network": self._get_network(),     # Legacy (will be removed later)
            "temperatures": temps,
            "gpu": gpu,
            "timestamp": time.time(),
            # Plugin-provided data (preferred path going forward)
            "cpu_plugin": cpu_data,
            "memory_plugin": memory_data,
            "disk_plugin": disk_data,
            "network_plugin": network_data,
        }
        return stats

    def _get_cpu(self) -> Dict[str, Any]:
        try:
            per_cpu = psutil.cpu_percent(percpu=True, interval=None)
            total = sum(per_cpu) / len(per_cpu) if per_cpu else 0

            return {
                "total_percent": round(total, 1),
                "per_core": [round(p, 1) for p in per_cpu],
                "logical_cores": len(per_cpu),
                "physical_cores": psutil.cpu_count(logical=False) or len(per_cpu)
            }
        except Exception as e:
            return {"error": str(e)}

    def _get_memory(self) -> Dict[str, Any]:
        try:
            mem = psutil.virtual_memory()
            data = {
                "total_gb": round(mem.total / (1024 ** 3), 2),
                "used_gb": round(mem.used / (1024 ** 3), 2),
                "available_gb": round(mem.available / (1024 ** 3), 2),
                "percent": round(mem.percent, 1),
                "cached_gb": round(getattr(mem, 'cached', 0) / (1024 ** 3), 2),
                "shared_gb": round(getattr(mem, 'shared', 0) / (1024 ** 3), 2),
                "buffers_gb": round(getattr(mem, 'buffers', 0) / (1024 ** 3), 2),
            }
            # Windows sometimes exposes these
            if hasattr(mem, 'active'):
                data["active_gb"] = round(mem.active / (1024 ** 3), 2)
            if hasattr(mem, 'inactive'):
                data["inactive_gb"] = round(mem.inactive / (1024 ** 3), 2)
            return data
        except Exception as e:
            return {"error": str(e)}

    def _get_disk(self) -> Dict[str, Any]:
        """Return disk usage for the primary drive + any additional drives.
        Also computes current read/write speeds (system-wide I/O activity).
        """
        result = {
            "primary": None,
            "others": [],
            "read_mb_s": 0.0,
            "write_mb_s": 0.0,
        }

        try:
            # === Disk I/O speeds (system-wide) ===
            current_io = psutil.disk_io_counters()
            now = time.time()

            if current_io is not None:
                if self._prev_disk_counters is None:
                    self._prev_disk_counters = current_io
                    self._prev_disk_time = now
                    result["total_read_mb"] = 0.0
                    result["total_write_mb"] = 0.0
                    result["read_count"] = 0
                    result["write_count"] = 0
                else:
                    elapsed = now - self._prev_disk_time
                    if elapsed < 0.5:
                        elapsed = 0.5

                    read_speed = (current_io.read_bytes - self._prev_disk_counters.read_bytes) / elapsed / (1024 * 1024)
                    write_speed = (current_io.write_bytes - self._prev_disk_counters.write_bytes) / elapsed / (1024 * 1024)

                    # Accumulate totals
                    self.total_disk_read_bytes += (current_io.read_bytes - self._prev_disk_counters.read_bytes)
                    self.total_disk_write_bytes += (current_io.write_bytes - self._prev_disk_counters.write_bytes)

                    result["read_mb_s"] = round(max(read_speed, 0), 1)
                    result["write_mb_s"] = round(max(write_speed, 0), 1)
                    result["total_read_mb"] = round(self.total_disk_read_bytes / (1024 * 1024), 1)
                    result["total_write_mb"] = round(self.total_disk_write_bytes / (1024 * 1024), 1)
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

    def _get_network(self) -> Dict[str, Any]:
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

    def _get_temperatures(self) -> Dict[str, Any]:
        """Collect temperature readings.

        On Windows this tries multiple sources:
        - Standard ACPI thermal zones (MSAcpi_ThermalZoneTemperature)
        - LibreHardwareMonitor / OpenHardwareMonitor (if the user has them running)

        On Linux/macOS it uses psutil.
        Returns a dict of {sensor_name: temperature_c} or empty dict.
        """
        temps = {}
        try:
            if platform.system() == "Windows":
                import wmi

                # 1. Classic ACPI thermal zones (works on some desktops/laptops)
                try:
                    w = wmi.WMI(namespace="root\\wmi")
                    for sensor in w.MSAcpi_ThermalZoneTemperature():
                        try:
                            temp = (sensor.CurrentTemperature / 10.0) - 273.15
                            desc = getattr(sensor, "Description", "Thermal")
                            key = "CPU" if "CPU" in desc.upper() or "CORE" in desc.upper() else desc
                            temps[key] = round(temp, 1)
                        except Exception:
                            continue
                except Exception:
                    pass

                # 2. LibreHardwareMonitor / OpenHardwareMonitor (very common & reliable)
                for namespace in ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor"):
                    try:
                        w = wmi.WMI(namespace=namespace)
                        for sensor in w.Sensor():
                            try:
                                if getattr(sensor, "SensorType", "") != "Temperature":
                                    continue
                                name = getattr(sensor, "Name", "Sensor")
                                value = getattr(sensor, "Value", None)
                                if value is not None:
                                    temps[name] = round(float(value), 1)
                            except Exception:
                                continue
                    except Exception:
                        pass

            else:
                # Linux / macOS
                temps_raw = psutil.sensors_temperatures()
                if temps_raw:
                    for chip_name, entries in temps_raw.items():
                        for entry in entries:
                            label = entry.label or chip_name
                            temps[label] = round(entry.current, 1)

        except Exception:
            pass

        return temps  # empty dict if nothing found (UI will show friendly message)

    def _get_gpu(self) -> Dict[str, Any]:
        """Collect GPU data using LibreHardwareMonitor / OpenHardwareMonitor if available."""
        result = {
            "usage": None,
            "temp": None,
            "power": None,
            "core_clock": None,
            "memory_clock": None,
            "fan": None,
            "memory_used": None,
            "memory_total": None,
        }

        try:
            import wmi

            for namespace in ("root\\LibreHardwareMonitor", "root\\OpenHardwareMonitor"):
                try:
                    w = wmi.WMI(namespace=namespace)
                    for sensor in w.Sensor():
                        try:
                            sensor_type = getattr(sensor, "SensorType", "")
                            name = (getattr(sensor, "Name", "") or "").upper()
                            value = getattr(sensor, "Value", None)

                            if value is None:
                                continue
                            value = float(value)

                            if sensor_type == "Load":
                                if "GPU" in name or "GRAPHICS" in name:
                                    if "MEMORY" in name or "VRAM" in name:
                                        result["memory_used"] = round(value, 1)
                                    else:
                                        result["usage"] = round(value, 1)

                            elif sensor_type == "Temperature":
                                if "GPU" in name or "GRAPHICS" in name:
                                    result["temp"] = round(value, 1)

                            elif sensor_type == "Power":
                                if "GPU" in name or "PACKAGE" in name:
                                    result["power"] = round(value, 1)

                            elif sensor_type == "Clock":
                                if "CORE" in name or "GPU" in name:
                                    result["core_clock"] = round(value, 0)
                                elif "MEMORY" in name:
                                    result["memory_clock"] = round(value, 0)

                            elif sensor_type == "Fan":
                                if "GPU" in name or "GRAPHICS" in name:
                                    result["fan"] = round(value, 0)

                            elif sensor_type == "SmallData":
                                # Sometimes used for memory total
                                if "MEMORY" in name and "TOTAL" in name:
                                    result["memory_total"] = round(value, 0)

                        except Exception:
                            continue
                except Exception:
                    continue
        except Exception:
            pass

        return result