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

os_type = get_os_type()

def stop_on_linux(port, env, service_name):
    try:
        if port:
            subprocess.run(["fuser", "-k", f"{port}/tcp"]) 
        else:
            import os
            import signal
            os.kill(os.getpid(), signal.SIGTERM)
    except Exception:
        import os
        import signal
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            pass

def stop_on_windows(port, env, service_name):
    print(f"Arrêt du processus sur le port {port}...")
    if port:
        cmd = f'FOR /F "tokens=5" %T IN (\'netstat -a -n -o ^| findstr :{port}\') DO taskkill /F /PID %T'
    else:
        cmd = 'taskkill /F /IM python.exe'
    try:
        subprocess.run(cmd, shell=True)
    except Exception:
        import os
        import signal
        try:
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception:
            pass
    print("Application stopped")

def stop(port=None, env=None, service_name=None):
    if service_name is None:
        service_name = get_service_name()
    if os_type == "linux":
        stop_on_linux(port, env, service_name)
    elif os_type == "windows":
        stop_on_windows(port, env, service_name)
    else:
        print(f"OS not supported: {os_type}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Stop Melodi")
    parser.add_argument("--port", type=int, help="Melodi port to stop")
    parser.add_argument("--env", type=str, help="Environment")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    args, unknown = parser.parse_known_args()
    stop(port=args.port, env=args.env, service_name=args.service_name)