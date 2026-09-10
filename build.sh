#!/bin/bash
# MELODI ERP Build Script

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="python3"

if ! command -v python3 &> /dev/null; then
    if command -v python &> /dev/null; then
        PYTHON_BIN="python"
    else
        echo "Erreur: Python n'est pas installé ou inaccessible dans le PATH."
        exit 1
    fi
fi

"$PYTHON_BIN" "$SCRIPT_DIR/scripts/build.py" "$@"
