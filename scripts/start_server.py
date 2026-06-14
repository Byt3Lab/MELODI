# Pour permettre un redémarrage sans coupure, vous devez lancer Hypercorn avec plusieurs processus ouvriers (workers). La règle générale est d'avoir 2×nombre de cœurs CPU+1.

# Exemple pour un serveur avec 2 cœurs CPU (5 workers) :
# hypercorn main:app --workers 5 --bind 127.0.0.1:8000

#!/bin/bash

# 2. Vous demandez à Hypercorn de recharger le code proprement
# pkill -HUP -f hypercorn

# echo "Application Quart rechargée avec succès sans interruption !"
import subprocess
from core.utils import get_os_type, get_cpu_count, get_port, join_paths
from core import PATH_DIR_RACINE

cpu_count = get_cpu_count()
port = get_port()
os_type = get_os_type()

def start_on_linux():
    hypercorn_path = join_paths(PATH_DIR_RACINE, "venv", "bin", "hypercorn")
    subprocess.run([hypercorn_path, "main:app", "--workers", str(cpu_count * 2 + 1), "--bind", f"127.0.0.1:{port}"])
    print(f"Application started on {port}")

def start_on_windows(): 
    python_path = join_paths(PATH_DIR_RACINE, "venv", "Scripts", "python.exe")
    subprocess.run([python_path, "main.py"])
    print(f"Application started on {port}")

if __name__ == "__main__":
    if os_type == "linux":
        start_on_linux()
    elif os_type == "windows":
        start_on_windows()
    else:
        print(f"OS not supported: {os_type}")

