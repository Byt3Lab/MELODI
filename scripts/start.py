import os
import subprocess
import sys

from core.utils import join_paths, path_exist, read_file, get_config

def start_server(host, port, env, plateform, service_name, mode="central"):
    from core import PATH_DIR_RACINE

    num_workers = os.environ.get("MELODI_WORKERS") or get_config("num_workers", default=1)
    base_dir = PATH_DIR_RACINE
    executable = sys.executable

    child_env = os.environ.copy()
    child_env["MELODI_ENV"] = str(env)
    child_env["MELODI_PLATFORM"] = str(plateform)
    child_env["MELODI_PORT"] = str(port)
    child_env["MELODI_SERVICE_NAME"] = str(service_name)
    child_env["MELODI_HOST"] = str(host)
    child_env["MELODI_SERVER_MODE"] = str(mode)
    
    def start_on_linux():
        if env == "prod":
            subprocess.run(
                [
                    executable,
                    "-m",
                    "hypercorn",
                    "main:app",
                    "--workers",
                    str(num_workers),
                    "--bind",
                    f"0.0.0.0:{port}",
                ],
                cwd=base_dir,
                env=child_env,
                check=True,
            )
            return

        subprocess.run(
                [
                    executable,
                    "main.py",
                    "--port",
                    str(port),
                ],
                cwd=base_dir,
                env=child_env,
                check=True,
            )

    def start_on_windows():
        subprocess.run(
            [
                executable,
                "main.py",
            ],
            cwd=base_dir,
            env=child_env,
            check=True,
        )

    def start_on_mac():
        start_on_linux()

    def start_on_docker():
        start_on_linux()

    if plateform == "auto":
        if sys.platform.startswith("linux"):
            plateform = "linux"
        elif sys.platform == "darwin":
            plateform = "mac"
        elif sys.platform.startswith("win"):
            plateform = "windows"
        else:
            print(f"OS not supported: {sys.platform}")
            return
    elif plateform == "darwin":
        plateform = "mac"

    print("Starting server ...")
    print(f"Port: {port}, Environment: {env}, Platform: {plateform}")
    child_env["MELODI_PLATFORM"] = str(plateform)

    if plateform == "linux":
        start_on_linux()
    elif plateform == "mac":
        start_on_mac()
    elif plateform == "windows":
        start_on_windows()
    elif plateform == "docker":
        start_on_docker()
    else:
        print(f"OS not supported: {plateform}")

def get_service_name():
    service_name = get_config("service_name")
    return str(service_name).strip() if service_name else "melodi"

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start Melodi Server")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Melodi server host")
    parser.add_argument("--port", type=int, default=3000, help="Melodi server port")
    parser.add_argument("--env", type=str, default="dev", help="Melodi server environment")
    parser.add_argument("--plateform", type=str, default="auto", help="Melodi server platform")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    parser.add_argument("--mode", type=str, default=os.environ.get("MELODI_SERVER_MODE") or get_config("server_mode", default="central"), help="Melodi server mode (central|local)")
    args, unknown = parser.parse_known_args()
    
    start_server(args.host, args.port, args.env, args.plateform, args.service_name, mode=args.mode)