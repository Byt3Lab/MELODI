import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

from core.utils import join_paths, path_exist, read_file, get_config

RESTART_EXIT_CODE = 42
RESTART_FLAG_FILENAME = ".restart_requested"


def get_restart_flag_path(base_dir: str | Path) -> Path:
    return Path(base_dir) / "storage" / RESTART_FLAG_FILENAME


def generate_boot_identity(last_boot_ts: int = 0) -> tuple[int, str]:
    boot_ts = max(int(time.time() * 1000), int(last_boot_ts) + 1)
    boot_id = f"{boot_ts}-{uuid.uuid4().hex[:8]}"
    return boot_ts, boot_id


def start_server(host, port, env, plateform, service_name):
    from core import PATH_DIR_RACINE

    base_dir = PATH_DIR_RACINE
    executable = sys.executable
    restart_flag = get_restart_flag_path(base_dir)

    child_env = os.environ.copy()
    child_env["MELODI_ENV"] = str(env)
    child_env["MELODI_PLATFORM"] = str(plateform)
    child_env["MELODI_PORT"] = str(port)
    child_env["MELODI_SERVICE_NAME"] = str(service_name)
    child_env["MELODI_HOST"] = str(host)
    child_env.pop("MELODI_SERVER_MODE", None)
    child_env["MELODI_SUPERVISED_BY_STARTER"] = "1"
    deployment_profile = (
        os.environ.get("MELODI_DEPLOYMENT_PROFILE")
        or get_config("deployment_profile")
        or "basic"
    ).strip().lower()
    child_env["MELODI_DEPLOYMENT_PROFILE"] = deployment_profile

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

    if plateform not in ("linux", "mac", "windows", "docker"):
        print(f"OS not supported: {plateform}")
        return

    print("Starting server ...")
    print(f"Port: {port}, Environment: {env}, Platform: {plateform}")
    child_env["MELODI_PLATFORM"] = str(plateform)

    def _build_command() -> list[str]:
        default_workers = 2 if deployment_profile in ("basic_plus", "advanced", "ultimate") else 1
        num_workers = os.environ.get("MELODI_WORKERS") or get_config("num_workers", default=default_workers)
        if plateform in ("linux", "mac", "docker"):
            if env == "prod":
                backlog = str(os.environ.get("MELODI_HYPERCORN_BACKLOG", "2048")).strip() or "2048"
                keep_alive = str(os.environ.get("MELODI_HYPERCORN_KEEP_ALIVE", "15")).strip() or "15"
                cmd = [
                    executable,
                    "-m",
                    "hypercorn",
                    "main:app",
                    "--workers",
                    str(num_workers),
                    "--backlog",
                    backlog,
                    "--keep-alive",
                    keep_alive,
                    "--bind",
                    f"0.0.0.0:{port}",
                ]
                disable_uvloop = str(os.environ.get("MELODI_DISABLE_UVLOOP", "")).strip().lower() in ("1", "true", "yes", "on")
                worker_class = "asyncio"
                if not disable_uvloop:
                    try:
                        import uvloop  # noqa: F401
                        cmd.extend(["--worker-class", "uvloop"])
                        worker_class = "uvloop"
                    except ImportError:
                        pass
                from core.adapters.json_provider import is_orjson_enabled
                json_engine = "orjson" if is_orjson_enabled() else "stdlib"
                print(f"[MELODI] Runtime ASGI: worker_class={worker_class} | json={json_engine} | workers={num_workers}")
                return cmd
            return [
                executable,
                "main.py",
                "--port",
                str(port),
            ]
        # windows
        return [
            executable,
            "main.py",
        ]

    is_docker = plateform == "docker"
    shutdown_requested = False
    active_proc = None
    prev_sigterm = None
    prev_sigint = None

    if is_docker:
        def _handle_docker_signal(signum, _frame):
            nonlocal shutdown_requested
            shutdown_requested = True
            if active_proc is not None and active_proc.poll() is None:
                try:
                    active_proc.terminate()
                except OSError:
                    pass

        try:
            prev_sigterm = signal.signal(signal.SIGTERM, _handle_docker_signal)
            prev_sigint = signal.signal(signal.SIGINT, _handle_docker_signal)
        except ValueError:
            # Signal handlers can only be registered from the main thread
            prev_sigterm = None
            prev_sigint = None

    last_boot_ts = 0
    try:
        while True:
            if restart_flag.exists():
                try:
                    restart_flag.unlink()
                except OSError:
                    pass

            last_boot_ts, boot_id = generate_boot_identity(last_boot_ts)
            run_env = child_env.copy()
            run_env["MELODI_BOOT_TS"] = str(last_boot_ts)
            run_env["MELODI_BOOT_ID"] = boot_id

            cmd = _build_command()
            try:
                if is_docker:
                    active_proc = subprocess.Popen(
                        cmd,
                        cwd=base_dir,
                        env=run_env,
                    )
                    while True:
                        try:
                            returncode = active_proc.wait(timeout=0.5)
                            break
                        except subprocess.TimeoutExpired:
                            if shutdown_requested:
                                try:
                                    active_proc.terminate()
                                    returncode = active_proc.wait(timeout=8)
                                except subprocess.TimeoutExpired:
                                    active_proc.kill()
                                    returncode = active_proc.wait()
                                break
                    active_proc = None
                else:
                    proc = subprocess.run(
                        cmd,
                        cwd=base_dir,
                        env=run_env,
                    )
                    returncode = getattr(proc, "returncode", 0)
            except KeyboardInterrupt:
                print("[MELODI] Arrêt du superviseur (KeyboardInterrupt).")
                return

            if is_docker and shutdown_requested:
                print("[MELODI] Arrêt propre du conteneur Docker (SIGTERM).")
                return

            if returncode == RESTART_EXIT_CODE or restart_flag.exists():
                try:
                    restart_flag.unlink(missing_ok=True)
                except OSError:
                    pass
                if deployment_profile == "ultimate":
                    print("[MELODI] Mode Ultime (Cluster) : sortie propre pour orchestration cluster.")
                    return
                print("[MELODI] Redémarrage demandé, relance du serveur...")
                continue

            if isinstance(returncode, int) and returncode != 0:
                raise subprocess.CalledProcessError(returncode, cmd)

            break
    finally:
        if is_docker:
            if prev_sigterm is not None:
                try:
                    signal.signal(signal.SIGTERM, prev_sigterm)
                except ValueError:
                    pass
            if prev_sigint is not None:
                try:
                    signal.signal(signal.SIGINT, prev_sigint)
                except ValueError:
                    pass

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
    args, unknown = parser.parse_known_args()
    
    start_server(args.host, args.port, args.env, args.plateform, args.service_name)