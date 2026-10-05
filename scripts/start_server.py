import os
import subprocess
from core.utils import join_paths

def start_server(port):
    from core.utils import get_os_type
    from core import PATH_DIR_RACINE

    os_type = get_os_type()
    num_workers = 1
    base_dir = PATH_DIR_RACINE

    def start_on_linux():
        venv_python = join_paths(base_dir, "venv", "bin", "python3")
        subprocess.run(
            [
                venv_python,
                "-m",
                "hypercorn",
                "main:app",
                "--workers",
                str(num_workers),
                "--bind",
                f"0.0.0.0:{port}",
            ],
            cwd=base_dir,
            check=True,
        )

    def start_on_windows():
        venv_python = join_paths(base_dir, "venv", "Scripts", "python.exe")
        subprocess.run(
            [
                venv_python,
                "-m",
                "hypercorn",
                "main:app",
                "--workers",
                str(num_workers),
                "--bind",
                f"0.0.0.0:{port}",
            ],
            cwd=base_dir,
            check=True,
        )

    if os_type == "linux":
        start_on_linux()
    elif os_type == "windows":
        start_on_windows()
    else:
        print(f"OS not supported: {os_type}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start Melodi Server")
    parser.add_argument("--port", type=int, default=5000, help="Melodi server port")
    args, unknown = parser.parse_known_args()
    
    start_server(args.port)