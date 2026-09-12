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

os_type = get_os_type()
cpu_count = get_cpu_count()

def start_on_linux(port, env, service_name):
    if env == "dev":
        subprocess.Popen(["./dev.sh", "--port", str(port)])
        return

    if is_service_installed(service_name, os_type):
        return
        
    from scripts.start_server import start_server
    start_server(port)

def start_on_windows(port, env, service_name):
    if env == "dev":
        subprocess.run(["powershell.exe", "-File", "dev.ps1", "--port", str(port)])
        return
    from scripts.start_server import start_server
    start_server(port)
        
def start(port=None, env=None, service_name=None):
    if port is None:
        port = 3000
    if env is None:
        env = "dev"
    if service_name is None:
        service_name = get_service_name()
    if os_type == "linux":
        start_on_linux(port, env, service_name)
    elif os_type == "windows":
        start_on_windows(port, env, service_name)
    else:
        print(f"OS not supported: {os_type}")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start Melodi")
    parser.add_argument("--port", type=int, default=5000, help="Melodi port to start")
    parser.add_argument("--env", type=str, default="prod", help="Melodi service name")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    args, unknown = parser.parse_known_args()
    start(port=args.port, env=args.env, service_name=args.service_name)