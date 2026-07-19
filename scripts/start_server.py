import os
import sys
import subprocess

def start_server(port):
    from core.utils import get_os_type, get_cpu_count, get_service_name
    from core import PATH_DIR_RACINE

    service_name = get_service_name()
    os_type = get_os_type()
    cpu_count = get_cpu_count()
    # num_workers = cpu_count * 2 + 1
    num_workers = 2
    basedir = PATH_DIR_RACINE

    def start_on_linux():
        # Use hypercorn from venv if found
        subprocess.run(["bash", "-c", f"source venv/bin/activate && hypercorn main:app --workers {num_workers} --bind 0.0.0.0:{port}"], cwd=basedir)

    def start_on_windows():
        subprocess.run(["powershell.exe", "-ExecutionPolicy", "Bypass", "-File", "dev.ps1"], cwd=basedir)

    if os_type == "linux":
        start_on_linux()
    elif os_type == "windows":
        start_on_windows()
    else:
        print(f"OS not supported: {os_type}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start Melodi Server")
    parser.add_argument("--port", type=int, help="Melodi server port")
    args, unknown = parser.parse_known_args()
    
    start_server(args.port)