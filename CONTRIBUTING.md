# Contributing to SystemPulse

Thank you for considering contributing to SystemPulse!

## Development Setup

1. Clone the repo
2. (Recommended) Create and activate a virtual environment
3. Install dependencies:
   ```bash
   pip install -r Deploy/requirements.txt
   ```
4. Run the app:
   ```bash
   python main.py --debug
   ```

## Code Style

- Follow PEP 8
- Keep methods reasonably small
- Prefer extracting logic into `ui/` or `core/` modules when possible

## Reporting Bugs

Please use the bug report template and include:
- Your OS and version
- Steps to reproduce
- Debug output when possible (`--debug` flag)

## Pull Requests

1. Create a feature branch from `main`
2. Make your changes
3. Test on your target platform(s)
4. Open a Pull Request with a clear description

We appreciate contributions that improve cross-platform support, performance, or usability!