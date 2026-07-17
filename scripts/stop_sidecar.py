import os
import json
import subprocess
from core.utils import get_os_type

def get_env_state():
    try:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(base_dir, "config", "env.txt"), "r") as f:
            return f.read().strip()
    except Exception:
        return "dev"

def stop_sidecar():
    os_type = get_os_type()
    env = get_env_state()
    
    # Determine default port
    default_port = 5001 if env == "prod" else 3001
    
    # Try to load config port
    port = default_port
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(base_dir, "config", "sidecar_conf.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                sidecar_config = json.load(f)
                port_val = int(sidecar_config.get("port", port))
                if env == "prod" and port_val == 3001:
                    port = 5001
                elif env == "dev" and port_val == 5001:
                    port = 3001
                else:
                    port = port_val
        except Exception:
            pass

    print(f"Stopping sidecar service on port {port}...")

    if os_type == "linux":
        try:
            # Kill process using the port
            subprocess.run(["fuser", "-k", f"{port}/tcp"], stderr=subprocess.DEVNULL)
        except Exception:
            pass
        try:
            # Kill by process name just in case
            subprocess.run(["pkill", "-f", "core/melodi_sidecar/application.py"], stderr=subprocess.DEVNULL)
        except Exception:
            pass
    elif os_type == "windows":
        cmd = f'FOR /F "tokens=5" %T IN (\'netstat -a -n -o ^| findstr :{port}\') DO taskkill /F /PID %T'
        try:
            subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL)
        except Exception:
            pass
    else:
        print(f"OS not supported: {os_type}")

    print("Sidecar stopped.")

if __name__ == "__main__":
    stop_sidecar()
