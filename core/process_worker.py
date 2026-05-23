"""
Process scanning background worker.

Used by the Tasks tab to perform the initial expensive process discovery
off the main thread so the UI stays responsive.
"""

from PyQt6.QtCore import QObject, pyqtSignal


class ProcessScanWorker(QObject):
    """
    Background worker that performs the expensive initial process discovery.
    This lets the Tasks tab appear instantly while we scan in the background.
    """

    scan_finished = pyqtSignal(list)  # emits the list of process row data

    def __init__(self, include_usernames=True):
        super().__init__()
        self.include_usernames = include_usernames

    def run(self):
        """Runs in the worker thread."""
        try:
            rows = self._perform_scan()
        except Exception:
            rows = []
        self.scan_finished.emit(rows)

    def _perform_scan(self):
        """
        Self-contained version of the fast discovery logic.
        Returns a list of rows ready for the table.
        Tuned aggressively for sub-second perceived load.
        """
        import psutil

        candidates = []

        # Very selective cheap pass
        for proc in psutil.process_iter(['pid', 'name', 'status', 'memory_percent']):
            try:
                pid = proc.info['pid']
                name = proc.info.get('name') or "Unknown"
                status = proc.info.get('status') or "unknown"
                mem = float(proc.info.get('memory_percent') or 0.0)

                if mem < 0.55:          # Higher bar than before for speed
                    continue

                candidates.append({
                    'pid': pid,
                    'name': name,
                    'status': status,
                    'mem_percent': mem,
                    'proc': proc
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        # Sort by memory and cap very tightly for first load
        candidates.sort(key=lambda x: x['mem_percent'], reverse=True)
        candidates = candidates[:50]   # Hard cap for <1s goal

        # Expensive work on a tiny set
        for item in candidates:
            p = item['proc']
            try:
                item['cpu_percent'] = p.cpu_percent(interval=None)
            except Exception:
                item['cpu_percent'] = 0.0
            try:
                item['num_threads'] = p.num_threads()
            except Exception:
                item['num_threads'] = 0

            if self.include_usernames:
                try:
                    username = p.username() or "Unknown"
                    item['username'] = username.split('\\')[-1]
                except Exception:
                    item['username'] = "Unknown"
            else:
                item['username'] = "..."

        # Build final interesting-only list (same thresholds as before)
        rows = []
        for item in candidates:
            cpu = round(item.get('cpu_percent', 0), 1)
            mem = round(item.get('mem_percent', 0), 1)
            if cpu >= 0.5 or mem >= 0.8:
                rows.append([
                    item['pid'],
                    item['name'],
                    cpu,
                    mem,
                    item.get('num_threads', 0),
                    item['status'],
                    item['username'],
                    ""
                ])

        rows.sort(key=lambda x: x[2], reverse=True)
        return rows
