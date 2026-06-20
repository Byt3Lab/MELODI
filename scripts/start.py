import subprocess
from core.utils import get_os_type, get_cpu_count, get_port, get_service_name
from scripts.utils import is_service_installed

service_name = get_service_name()
os_type = get_os_type()

def start_on_linux():
    if is_service_installed(service_name, os_type):
        subprocess.run(["systemctl", "enable", service_name])
        subprocess.run(["systemctl", "start", service_name])
    else :
        from .start_server import start_on_linux
        start_on_linux()

def start_on_windows(): 
    if is_service_installed(service_name, os_type):
        subprocess.run(["sc", "start", service_name])
    else : 
        from .start_server import start_on_windows
        start_on_windows()

if os_type == "linux":
    start_on_linux()
elif os_type == "windows":
    start_on_windows()
else:
    print(f"OS not supported: {os_type}")

