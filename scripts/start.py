import os
import sys
import subprocess

# Auto-activate venv
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
venv_bin = os.path.join(base_dir, "venv", "bin")
os.environ["PATH"] = venv_bin + os.path.pathsep + os.environ.get("PATH", "")

activate_this = os.path.join(venv_bin, "activate_this.py")
if os.path.exists(activate_this):
    with open(activate_this) as f:
        exec(f.read(), {'__file__': activate_this})
else:
    import site
    lib_dir = os.path.join(base_dir, "venv", "lib")
    if os.path.exists(lib_dir):
        for subdir in os.listdir(lib_dir):
            site_pack = os.path.join(lib_dir, subdir, "site-packages")
            if os.path.exists(site_pack):
                site.addsitedir(site_pack)

from core.utils import get_os_type, get_cpu_count, get_service_name
from scripts.utils import is_service_installed

service_name = get_service_name()
os_type = get_os_type()
cpu_count = get_cpu_count()

def start_on_linux():
    if is_service_installed(service_name, os_type):
        subprocess.run(["systemctl", "enable", service_name])
        subprocess.run(["systemctl", "start", service_name])
    else :
        import scripts.start_server

def start_on_windows():
    if is_service_installed(service_name, os_type):
        subprocess.run(["sc", "start", service_name])
    else :
        import scripts.start_server

def start():
    if os_type == "linux":
        start_on_linux()
    elif os_type == "windows":
        start_on_windows()
    else:
        print(f"OS not supported: {os_type}")

start()