# Pour permettre un redémarrage sans coupure, vous devez lancer Hypercorn avec plusieurs processus ouvriers (workers). La règle générale est d'avoir 2×nombre de cœurs CPU+1.

# Exemple pour un serveur avec 2 cœurs CPU (5 workers) :
# hypercorn main:app --workers 5 --bind 127.0.0.1:8000

#!/bin/bash

# 2. Vous demandez à Hypercorn de recharger le code proprement
# pkill -HUP -f hypercorn

# echo "Application Quart rechargée avec succès sans interruption !"
import subprocess
from core.utils import get_os_type, get_service_name
from .utils import is_service_installed
import re

os_type = get_os_type()
service_name = get_service_name()

def get_app_port():
    try:
        with open("main.py", "r") as f:
            content = f.read()
            match = re.search(r"port\s*=\s*(\d+)", content)
            if match:
                return match.group(1)
    except Exception:
        pass
    return "3000"

def get_env_state():
    try:
        with open("config/env.txt", "r") as f:
            return f.read().strip()
    except Exception:
        return "dev"

def stop_on_linux(env=None):
    if env is None:
        env = get_env_state()
        
    if env == "prod":
        if is_service_installed(service_name, os_type):
            subprocess.run(["systemctl", "stop", service_name])
            subprocess.run(["systemctl", "disable", service_name])
        else:
            subprocess.run(["pkill", "-HUP", "-f", "hypercorn"]) 
    else:
        port = get_app_port()
        print(f"Arrêt du processus sur le port {port}...")
        subprocess.run(["fuser", "-k", f"{port}/tcp"]) 

def stop_on_windows(env=None):
    if env is None:
        env = get_env_state()
        
    if env == "prod":
        subprocess.run(["sc", "stop", service_name])
    else:
        port = get_app_port()
        print(f"Arrêt du processus sur le port {port}...")
        cmd = f'FOR /F "tokens=5" %T IN (\'netstat -a -n -o ^| findstr :{port}\') DO taskkill /F /PID %T'
        subprocess.run(cmd, shell=True)
    print("Application stopped")

if os_type == "linux":
    stop_on_linux()
elif os_type == "windows":
    stop_on_windows()
else:
    print(f"OS not supported: {os_type}")