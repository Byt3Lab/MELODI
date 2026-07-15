import subprocess
from core.utils import get_os_type, get_cpu_count, get_port, get_service_name
from scripts.utils import is_service_installed

service_name = get_service_name()
os_type = get_os_type()
cpu_count = get_cpu_count()
port = get_port()

def get_env_state():
    try:
        with open("config/env.txt", "r") as f:
            return f.read().strip()
    except Exception:
        return "dev"

def start_on_linux():
    env = get_env_state()
        
    if env == "prod":
        if is_service_installed(service_name, os_type):
            subprocess.run(["systemctl", "enable", service_name])
            subprocess.run(["systemctl", "start", service_name])
        else :
            subprocess.run(["hypercorn", "main:app", "--workers", str(cpu_count * 2 + 1), "--bind", f"[IP_ADDRESS]:{port}"])
    else :
        subprocess.run(["python3", "main.py"])


def start_on_windows():
    env = get_env_state()
        
    if env == "prod" :
        if is_service_installed(service_name, os_type):
            subprocess.run(["sc", "start", service_name])
        else :
            subprocess.run(["python", "main.py"])
    else : 
        subprocess.run(["python", "main.py"])

def start():
    if os_type == "linux":
        start_on_linux()
    elif os_type == "windows":
        start_on_windows()
    else:
        print(f"OS not supported: {os_type}")

if __name__ == "__main__":
    start()

