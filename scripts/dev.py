#!/usr/bin/env python3
"""
MELODI ERP - Dev Mode Launcher Script
Launches the development server (main.py).
"""

import sys
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAIN_PY = PROJECT_ROOT / "main.py"

def main():
    cmd = [sys.executable, str(MAIN_PY)] + sys.argv[1:]
    result = subprocess.run(cmd)
    sys.exit(result.returncode)

if __name__ == "__main__":
    main()
