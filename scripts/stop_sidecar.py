import os
import json
import subprocess
from core.utils import get_os_type

def stop_sidecar(port):
    os_type = get_os_type()

    if os_type == "linux":
        try:
            subprocess.run(["fuser", "-k", f"{port}/tcp"], stderr=subprocess.DEVNULL)
        except Exception:
            pass
        try:
            res = subprocess.run(["lsof", "-t", f"-i:{port}"], capture_output=True, text=True)
            pids = res.stdout.strip().split()
            for pid in pids:
                if pid and pid.isdigit():
                    subprocess.run(["kill", "-9", pid], stderr=subprocess.DEVNULL)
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

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Stop Melodi Sidecar")
    parser.add_argument("--port", type=int, help="Melodi Sidecar port to stop")
    args, unknown = parser.parse_known_args()
    stop_sidecar(args.port)
