"""
Platform detection and feature availability helpers.

This module helps the rest of the application gracefully handle
Windows-only features when running on Linux or other platforms.
"""

import platform
import sys


def is_windows() -> bool:
    """Return True if running on Windows."""
    return sys.platform.startswith("win") or platform.system().lower() == "windows"


def is_linux() -> bool:
    """Return True if running on Linux."""
    return sys.platform.startswith("linux") or platform.system().lower() == "linux"


def is_macos() -> bool:
    """Return True if running on macOS."""
    return sys.platform.startswith("darwin") or platform.system().lower() == "darwin"


# Feature flags for tabs / major features that are currently Windows-only
WINDOWS_ONLY_FEATURES = {
    "startup_programs",
    "power_battery",
    "detailed_wmi_system_info",   # Full System Info tab (many WMI queries)
    "librehardwaremonitor_temps", # GPU + Temperature via Libre/OpenHardwareMonitor
    "windows_power_plans",
    "windows_registry_startup",
    "task_scheduler",
}


def supports_feature(feature: str) -> bool:
    """
    Check if a given feature is supported on the current platform.

    Example:
        if not supports_feature("startup_programs"):
            # hide or disable the Startup tab
    """
    if feature in WINDOWS_ONLY_FEATURES:
        return is_windows()
    return True


def get_platform_name() -> str:
    """Return a human-friendly platform name."""
    if is_windows():
        return "Windows"
    elif is_linux():
        return "Linux"
    elif is_macos():
        return "macOS"
    else:
        return platform.system()
