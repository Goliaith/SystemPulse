#!/bin/bash
set -e

echo "========================================"
echo "  Building SystemPulse (Linux)"
echo "========================================"

# Activate virtual environment if you use one
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt pyinstaller

# Clean previous builds
rm -rf build dist

# Build using PyInstaller (you may want a Linux-specific .spec later)
pyinstaller --onefile --windowed --name "SystemPulse" ../main.py

echo ""
echo "Build complete!"
echo "Executable is in: dist/SystemPulse"
echo ""
echo "For a more polished Linux package, consider:"
echo "  - Creating a .desktop file"
echo "  - Packaging as AppImage or .deb"
echo "  - Using linuxdeploy or similar tools"