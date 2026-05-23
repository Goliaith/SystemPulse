"""
System Information Tab

Tab creation, lazy initialization, progressive population logic, and all
WMI-backed data getter methods (_get_*_info) for deep system information.
"""

import time

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QScrollArea, QLabel, QPushButton, QFrame
from PyQt6.QtCore import QTimer, Qt

from ui.helpers import create_value_row


def create_system_info_tab(window):
    """Creates the System Information tab with deep WMI data."""

    # === Attach shims VERY EARLY to prevent AttributeError on signal connections ===
    window._populate_system_info = lambda force=False: _populate_system_info(window, force)
    window._submit_expensive_sections = lambda: _submit_expensive_sections(window)
    window._on_section_ready = lambda result: _on_section_ready(window, result)
    window._add_info_section = lambda title, data: _add_info_section(window, title, data)
    window._show_system_info_loading = lambda: _show_system_info_loading(window)
    window._clear_system_info_loading = lambda: _clear_system_info_loading(window)

    # System Info data getters (WMI-based) — shims for the moved methods
    window._get_computer_system_info = lambda: _get_computer_system_info()
    window._get_os_info = lambda: _get_os_info()
    window._get_cpu_info = lambda: _get_cpu_info()
    window._get_memory_info = lambda: _get_memory_info()
    window._get_motherboard_info = lambda: _get_motherboard_info()
    window._get_graphics_info = lambda: _get_graphics_info()
    window._get_storage_info = lambda: _get_storage_info()
    window._get_network_adapters_info = lambda: _get_network_adapters_info()

    tab = QWidget()
    layout = QVBoxLayout(tab)
    layout.setContentsMargins(16, 16, 16, 16)
    layout.setSpacing(12)

    # Header
    header = QLabel("System Information")
    header.setStyleSheet("font-size: 18px; font-weight: 600;")
    layout.addWidget(header)

    # Scroll area for content
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

    content = QWidget()
    content_layout = QVBoxLayout(content)
    content_layout.setSpacing(16)

    # We'll populate this with data - lazy on first tab visit
    window.system_info_content = content_layout

    scroll.setWidget(content)
    layout.addWidget(scroll, 1)

    # Refresh button - always forces fresh data (bypasses cache)
    refresh_btn = QPushButton("Refresh Information")
    refresh_btn.clicked.connect(lambda: window._populate_system_info(force=True))
    layout.addWidget(refresh_btn)

    return tab


def initialize_system_info_tab(window):
    """Lazily build the real System Info tab and replace placeholder."""
    if getattr(window, '_system_info_tab_initialized', False):
        return
    real_tab = create_system_info_tab(window)
    for i in range(window.main_tabs.count()):
        if window.main_tabs.tabText(i) == "System Info":
            window.main_tabs.blockSignals(True)
            window.main_tabs.removeTab(i)
            window.main_tabs.insertTab(i, real_tab, "System Info")
            window.main_tabs.blockSignals(False)

            window.main_tabs.setCurrentIndex(i)
            break
    window._system_info_tab_initialized = True
    QTimer.singleShot(10, window._populate_system_info)


# =============================================================================
# System Info Tab - Core Logic (moved from main.py)
# =============================================================================

def _populate_system_info(window, force=False):
    """Populate the System Info tab.

    - Uses cache if available and not forcing.
    - Otherwise kicks off parallel background collection.
    - Populates sections progressively as they arrive.
    """
    # Clear previous content
    while window.system_info_content.count():
        item = window.system_info_content.takeAt(0)
        if item.widget():
            item.widget().deleteLater()

    # Check cache first (unless force refresh)
    now = time.time()
    if (not force and
            getattr(window, '_system_info_cache', None) is not None and
            now - getattr(window, '_system_info_cache_time', 0) < getattr(window, '_system_info_cache_ttl', 45)):
        for title, data in window._system_info_cache.items():
            _add_info_section(window, title, data)
        return

    # Start fresh load
    window._current_system_info_results = {}
    window._pending_system_info_sections = set()
    window._core_pending = set()

    _show_system_info_loading(window)

    # Core (fast) sections — shown first for better perceived speed
    core_getters = [
        ("Computer System", window._get_computer_system_info),
        ("Operating System", window._get_os_info),
        ("Processor", window._get_cpu_info),
        ("Memory", window._get_memory_info),
        ("Motherboard & BIOS", window._get_motherboard_info),
    ]

    # More expensive sections — loaded after core ones
    expensive_getters = [
        ("Graphics Adapters", window._get_graphics_info),
        ("Storage Devices", window._get_storage_info),
        ("Network Adapters", window._get_network_adapters_info),
    ]

    def _fetch_section(title, getter):
        """Runs in worker thread."""
        try:
            return title, getter()
        except Exception as e:
            return title, [("Error", str(e))]

    # Submit core sections first
    for title, getter in core_getters:
        window._pending_system_info_sections.add(title)
        window._core_pending.add(title)
        window.worker_pool.run(
            _fetch_section, title, getter,
            on_result=window._on_section_ready
        )

    # If there were no core sections for some reason, submit expensive immediately
    if not window._core_pending:
        _submit_expensive_sections(window)


def _submit_expensive_sections(window):
    """Submit the slower sections after core ones are done."""
    expensive_getters = [
        ("Graphics Adapters", window._get_graphics_info),
        ("Storage Devices", window._get_storage_info),
        ("Network Adapters", window._get_network_adapters_info),
    ]

    def _fetch_section(title, getter):
        try:
            return title, getter()
        except Exception as e:
            return title, [("Error", str(e))]

    for title, getter in expensive_getters:
        window._pending_system_info_sections.add(title)
        window.worker_pool.run(
            _fetch_section, title, getter,
            on_result=window._on_section_ready
        )


def _show_system_info_loading(window):
    """Show a loading indicator while data is being collected in the background."""
    label = QLabel("Loading system information...")
    label.setStyleSheet("color: #888888; font-size: 14px; padding: 20px;")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    window.system_info_content.addWidget(label)
    window._system_info_loading_label = label


def _clear_system_info_loading(window):
    """Remove the loading indicator if present."""
    if hasattr(window, '_system_info_loading_label'):
        window._system_info_loading_label.deleteLater()
        del window._system_info_loading_label


def _on_section_ready(window, result):
    """Called when one section finishes collecting (progressive population)."""
    title, data = result

    # Remove from loading state on first arrival
    if hasattr(window, '_system_info_loading_label'):
        _clear_system_info_loading(window)

    _add_info_section(window, title, data)

    # Track for caching
    window._current_system_info_results[title] = data
    window._pending_system_info_sections.discard(title)

    # If this was a core section, check if all core are done → submit expensive ones
    if title in getattr(window, '_core_pending', set()):
        window._core_pending.discard(title)
        if not window._core_pending:
            _submit_expensive_sections(window)

    # If everything arrived, cache the full result
    if not window._pending_system_info_sections:
        window._system_info_cache = window._current_system_info_results.copy()
        window._system_info_cache_time = time.time()


def _add_info_section(window, title: str, data: list):
    """Add a section with title and key-value rows."""
    section = QFrame()
    section.setObjectName("infoSection")
    section_layout = QVBoxLayout(section)

    title_label = QLabel(title)
    title_label.setObjectName("sectionTitle")
    section_layout.addWidget(title_label)

    for label, value in data:
        # Uses the rich version that returns a QWidget (still on the main window for now)
        widget = create_value_row(label, str(value))
        section_layout.addWidget(widget)

    window.system_info_content.addWidget(section)


# =============================================================================
# System Info WMI Data Getters (moved from main.py SystemPulseWindow)
# These perform the actual queries; optional w param allows reusing a WMI connection.
# =============================================================================

def _get_computer_system_info(w=None):
    import wmi
    if w is None:
        w = wmi.WMI()
    cs = w.Win32_ComputerSystem()[0]
    return [
        ("Manufacturer", cs.Manufacturer),
        ("Model", cs.Model),
        ("System Type", cs.SystemType),
        ("Total Physical Memory", f"{int(cs.TotalPhysicalMemory) // (1024**3)} GB"),
        ("Number of Processors", str(cs.NumberOfProcessors)),
    ]


def _get_os_info(w=None):
    import platform
    import wmi
    if w is None:
        w = wmi.WMI()
    os = w.Win32_OperatingSystem()[0]
    return [
        ("Operating System", os.Caption),
        ("Version", os.Version),
        ("Build Number", os.BuildNumber),
        ("Architecture", platform.architecture()[0]),
        ("Registered User", os.RegisteredUser),
        ("Install Date", os.InstallDate),
    ]


def _get_cpu_info(w=None):
    import wmi
    import psutil
    if w is None:
        w = wmi.WMI()
    cpu = w.Win32_Processor()[0]
    return [
        ("Name", cpu.Name.strip()),
        ("Manufacturer", cpu.Manufacturer),
        ("Cores", str(psutil.cpu_count(logical=False))),
        ("Logical Processors", str(psutil.cpu_count(logical=True))),
        ("Max Clock Speed", f"{cpu.MaxClockSpeed} MHz"),
        ("Architecture", str(cpu.Architecture)),
    ]


def _get_memory_info():
    import psutil
    mem = psutil.virtual_memory()
    return [
        ("Total", f"{mem.total // (1024**3)} GB"),
        ("Available", f"{mem.available // (1024**3)} GB"),
        ("Used", f"{mem.used // (1024**3)} GB"),
        ("Percent Used", f"{mem.percent}%"),
    ]


def _get_motherboard_info(w=None):
    import wmi
    if w is None:
        w = wmi.WMI()
    board = w.Win32_BaseBoard()[0]
    bios = w.Win32_BIOS()[0]
    return [
        ("Motherboard", board.Product),
        ("Manufacturer", board.Manufacturer),
        ("BIOS Version", bios.SMBIOSBIOSVersion),
        ("BIOS Release Date", bios.ReleaseDate),
    ]


def _get_graphics_info(w=None):
    import wmi
    if w is None:
        w = wmi.WMI()
    gpus = w.Win32_VideoController()
    result = []
    for gpu in gpus:
        result.append((gpu.Name, f"{gpu.AdapterRAM // (1024**2)} MB" if gpu.AdapterRAM else "Unknown"))
    return result if result else [("No GPU detected", "")]


def _get_storage_info(w=None):
    import wmi
    if w is None:
        w = wmi.WMI()
    drives = w.Win32_DiskDrive()
    result = []
    for drive in drives:
        size = int(drive.Size) // (1024**3) if drive.Size else 0
        result.append((drive.Caption, f"{size} GB"))
    return result if result else [("No drives detected", "")]


def _get_network_adapters_info(w=None):
    import wmi
    if w is None:
        w = wmi.WMI()
    adapters = w.Win32_NetworkAdapter()
    result = []
    for adapter in adapters:
        if adapter.NetEnabled:
            result.append((adapter.Name, "Enabled"))
    return result[:6] if result else [("No active adapters", "")]
