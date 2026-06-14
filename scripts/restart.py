from .utils import is_service_installed
from core.utils import get_os_type, get_service_name
import subprocess

os_type = get_os_type()
service_name = get_service_name()

if os_type == "linux":
    if is_service_installed(service_name, os_type):
        subprocess.run(["systemctl", "restart", service_name])
    else:
        subprocess.run(["pkill", "-HUP", "-f", "hypercorn"])
    print("Application restarted")
elif os_type == "windows":
    if is_service_installed(service_name, os_type):
        subprocess.run(["sc", "restart", service_name])
    else:
        subprocess.run(["taskkill", "/F", "/IM", "python.exe"])
    print("Application restarted")
else:
    print(f"OS not supported: {os_type}")
