import getpass
import os
import plistlib
import shlex
import shutil
import subprocess
import sys
import textwrap

from core import PATH_DIR_RACINE
from core.utils import get_os_type, get_service_name, join_paths
from .utils import (
    get_mac_service_label,
    is_admin,
    is_service_installed,
    is_windows_service_installed,
    is_windows_task_installed,
)

os_type = get_os_type()
base_dir = PATH_DIR_RACINE


def resolve_python_executable(target_os: str, python_override: str | None = None) -> str:
    """Resolve the Python interpreter to use for running the MELODI service."""
    if python_override:
        return python_override

    candidates = (
        [
            join_paths(base_dir, "venv", "bin", "python3"),
            join_paths(base_dir, ".venv", "bin", "python3"),
            join_paths(base_dir, "venv", "bin", "python"),
            join_paths(base_dir, ".venv", "bin", "python"),
        ]
        if target_os in ("linux", "mac", "darwin")
        else [
            join_paths(base_dir, "venv", "Scripts", "python.exe"),
            join_paths(base_dir, ".venv", "Scripts", "python.exe"),
        ]
    )

    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate

    return sys.executable


def build_start_args(
    plateform: str,
    host: str,
    port: int,
    env: str,
    service_name: str,
    mode: str | None = None,
) -> list[str]:
    """Build `-m scripts.start` arguments aligned with Dockerfile and scripts/start.py."""
    args = [
        "-m",
        "scripts.start",
        "--plateform",
        str(plateform),
        "--env",
        str(env),
        "--port",
        str(port),
        "--service_name",
        str(service_name),
        "--host",
        str(host),
    ]
    if mode:
        args.extend(["--mode", str(mode)])
    return args


def _resolve_linux_user(user_override: str | None = None) -> str:
    if user_override:
        return user_override
    return os.environ.get("SUDO_USER") or os.environ.get("USER") or getpass.getuser()


def _find_nssm() -> str | None:
    found = shutil.which("nssm")
    if found:
        return found
    for rel in (
        join_paths(base_dir, "scripts", "nssm.exe"),
        join_paths(base_dir, "tools", "nssm.exe"),
    ):
        if os.path.isfile(rel):
            return rel
    return None


def install_linux_service(
    port: int = 5000,
    service_name: str = get_service_name(),
    host: str = "0.0.0.0",
    env: str = "prod",
    mode: str | None = None,
    user: str | None = None,
    python_path: str | None = None,
    force: bool = False,
) -> bool:
    """Install (or update with force=True) a systemd service unit on Linux."""
    already_installed = is_service_installed(service_name, "linux")
    if already_installed and not force:
        print(
            f"✅ Le service '{service_name}' est déjà installé sur le système. "
            "Utilisez --force pour le mettre à jour."
        )
        return True

    python_exe = resolve_python_executable("linux", python_path)
    if not os.path.isfile(python_exe):
        print(f"❌ Exécutable Python introuvable : {python_exe}")
        return False

    service_user = _resolve_linux_user(user)
    start_args = build_start_args("linux", host, port, env, service_name, mode=mode)
    exec_start = " ".join(shlex.quote(part) for part in [python_exe, *start_args])
    service_path = f"/etc/systemd/system/{service_name}.service"

    service_content = textwrap.dedent(
        f"""\
        [Unit]
        Description=MELODI ERP Application Service ({service_name})
        After=network.target

        [Service]
        Type=simple
        User={service_user}
        WorkingDirectory={base_dir}
        Environment=PYTHONUNBUFFERED=1
        ExecStart={exec_start}
        Restart=always
        RestartSec=5
        StandardOutput=journal
        StandardError=journal

        [Install]
        WantedBy=multi-user.target
        """
    )

    try:
        with open(service_path, "w", encoding="utf-8") as f:
            f.write(service_content)

        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "enable", f"{service_name}.service"], check=True)
        subprocess.run(["systemctl", "restart", f"{service_name}.service"], check=True)

        print(f"🚀 Le service Linux '{service_name}' a été installé et démarré avec succès !")
        print(f"   Commande : {exec_start}")
        print(f"   Statut   : sudo systemctl status {service_name}")
        print(f"   Logs     : sudo journalctl -u {service_name} -f")
        return True
    except Exception as e:
        print(f"❌ Échec de l'installation du service Linux : {e}")
        return False


def _install_windows_nssm(
    nssm_exe: str,
    python_exe: str,
    start_args: list[str],
    service_name: str,
    force: bool,
) -> bool:
    if is_windows_service_installed(service_name):
        if not force:
            print(
                f"✅ Le service Windows '{service_name}' est déjà installé. "
                "Utilisez --force pour le réinstaller."
            )
            return True
        subprocess.run([nssm_exe, "stop", service_name], check=False)
        subprocess.run([nssm_exe, "remove", service_name, "confirm"], check=True)

    logs_dir = join_paths(base_dir, "storage", "logs")
    os.makedirs(logs_dir, exist_ok=True)
    log_file = join_paths(logs_dir, f"{service_name}.log")
    args_str = subprocess.list2cmdline(start_args)

    subprocess.run([nssm_exe, "install", service_name, python_exe, args_str], check=True)
    subprocess.run([nssm_exe, "set", service_name, "AppDirectory", base_dir], check=True)
    subprocess.run(
        [nssm_exe, "set", service_name, "DisplayName", f"MELODI ERP ({service_name})"],
        check=True,
    )
    subprocess.run(
        [nssm_exe, "set", service_name, "Description", "MELODI ERP Application Service"],
        check=True,
    )
    subprocess.run([nssm_exe, "set", service_name, "Start", "SERVICE_AUTO_START"], check=True)
    subprocess.run(
        [nssm_exe, "set", service_name, "AppEnvironmentExtra", "PYTHONUNBUFFERED=1"],
        check=True,
    )
    subprocess.run([nssm_exe, "set", service_name, "AppStdout", log_file], check=True)
    subprocess.run([nssm_exe, "set", service_name, "AppStderr", log_file], check=True)
    subprocess.run([nssm_exe, "set", service_name, "AppRotateFiles", "1"], check=True)
    subprocess.run([nssm_exe, "start", service_name], check=True)

    print(f"🚀 Le service Windows '{service_name}' (NSSM) a été installé et démarré avec succès !")
    print(f"   Logs : {log_file}")
    return True


def _install_windows_schtasks(
    python_exe: str,
    start_args: list[str],
    service_name: str,
    force: bool,
) -> bool:
    if is_windows_task_installed(service_name) and not force:
        print(
            f"✅ La tâche système Windows '{service_name}' est déjà installée. "
            "Utilisez --force pour la mettre à jour."
        )
        return True

    services_dir = join_paths(base_dir, "storage", "services")
    logs_dir = join_paths(base_dir, "storage", "logs")
    os.makedirs(services_dir, exist_ok=True)
    os.makedirs(logs_dir, exist_ok=True)

    bat_path = join_paths(services_dir, f"{service_name}_run.bat")
    log_file = join_paths(logs_dir, f"{service_name}.log")
    cmd_line = subprocess.list2cmdline([python_exe, *start_args])

    bat_content = (
        "@echo off\r\n"
        f'cd /d "{base_dir}"\r\n'
        "set PYTHONUNBUFFERED=1\r\n"
        f'{cmd_line} >> "{log_file}" 2>&1\r\n'
    )
    with open(bat_path, "w", encoding="utf-8") as f:
        f.write(bat_content)

    subprocess.run(
        [
            "schtasks",
            "/Create",
            "/TN",
            service_name,
            "/TR",
            f'"{bat_path}"',
            "/SC",
            "ONSTART",
            "/RU",
            "SYSTEM",
            "/RL",
            "HIGHEST",
            "/F",
        ],
        check=True,
    )
    subprocess.run(["schtasks", "/Run", "/TN", service_name], check=True)

    print(f"🚀 Le service Windows '{service_name}' (Tâche planifiée SYSTEM) a été créé et démarré !")
    print(f"   Lanceur : {bat_path}")
    print(f"   Logs    : {log_file}")
    print(
        "   Astuce  : Pour un service natif dans services.msc, installez NSSM "
        "(ex: winget install nssm) puis relancez avec --force."
    )
    return True


def install_windows_service(
    port: int = 5000,
    service_name: str = get_service_name(),
    host: str = "0.0.0.0",
    env: str = "prod",
    mode: str | None = None,
    python_path: str | None = None,
    backend: str = "auto",
    force: bool = False,
) -> bool:
    """Install a Windows system service via NSSM (if available) or Task Scheduler."""
    python_exe = resolve_python_executable("windows", python_path)
    if not os.path.isfile(python_exe):
        print(f"❌ Exécutable Python introuvable : {python_exe}")
        return False

    start_args = build_start_args("windows", host, port, env, service_name, mode=mode)
    nssm_exe = _find_nssm()

    try:
        if backend == "nssm":
            if not nssm_exe:
                print("❌ NSSM introuvable dans le PATH (installez-le via 'winget install nssm').")
                return False
            return _install_windows_nssm(nssm_exe, python_exe, start_args, service_name, force)

        if backend == "schtasks":
            return _install_windows_schtasks(python_exe, start_args, service_name, force)

        if nssm_exe:
            return _install_windows_nssm(nssm_exe, python_exe, start_args, service_name, force)
        return _install_windows_schtasks(python_exe, start_args, service_name, force)
    except Exception as e:
        print(f"❌ Échec de l'installation du service Windows : {e}")
        return False


def install_mac_service(
    port: int = 5000,
    service_name: str = get_service_name(),
    host: str = "0.0.0.0",
    env: str = "prod",
    mode: str | None = None,
    user: str | None = None,
    python_path: str | None = None,
    force: bool = False,
) -> bool:
    """Install (or update with force=True) a launchd LaunchDaemon on macOS."""
    label = get_mac_service_label(service_name)
    plist_path = f"/Library/LaunchDaemons/{label}.plist"

    if (is_service_installed(service_name, "mac") or os.path.exists(plist_path)) and not force:
        print(
            f"✅ Le service macOS '{service_name}' ({label}) est déjà installé sur le système. "
            "Utilisez --force pour le mettre à jour."
        )
        return True

    python_exe = resolve_python_executable("mac", python_path)
    if not os.path.isfile(python_exe):
        print(f"❌ Exécutable Python introuvable : {python_exe}")
        return False

    service_user = _resolve_linux_user(user)
    start_args = build_start_args("mac", host, port, env, service_name, mode=mode)
    logs_dir = join_paths(base_dir, "storage", "logs")
    os.makedirs(logs_dir, exist_ok=True)
    log_file = join_paths(logs_dir, f"{service_name}.log")

    plist_data = {
        "Label": label,
        "ProgramArguments": [python_exe, *start_args],
        "WorkingDirectory": base_dir,
        "EnvironmentVariables": {
            "PYTHONUNBUFFERED": "1",
        },
        "RunAtLoad": True,
        "KeepAlive": True,
        "StandardOutPath": log_file,
        "StandardErrorPath": log_file,
    }
    if service_user and service_user != "root":
        plist_data["UserName"] = service_user

    try:
        subprocess.run(["launchctl", "bootout", f"system/{label}"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if os.path.exists(plist_path):
            subprocess.run(["launchctl", "unload", "-w", plist_path], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        with open(plist_path, "wb") as f:
            plistlib.dump(plist_data, f)
        os.chmod(plist_path, 0o644)

        bootstrap_res = subprocess.run(["launchctl", "bootstrap", "system", plist_path], check=False)
        if bootstrap_res.returncode != 0:
            subprocess.run(["launchctl", "load", "-w", plist_path], check=True)
        subprocess.run(["launchctl", "kickstart", "-k", f"system/{label}"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        print(f"🚀 Le service macOS '{service_name}' ({label}) a été installé et démarré avec succès !")
        print(f"   Plist  : {plist_path}")
        print(f"   Logs   : {log_file}")
        print(f"   Statut : sudo launchctl print system/{label}")
        return True
    except Exception as e:
        print(f"❌ Échec de l'installation du service macOS : {e}")
        return False


def install_service(
    port: int = 5000,
    service_name: str = get_service_name(),
    host: str = "0.0.0.0",
    env: str = "prod",
    mode: str | None = None,
    user: str | None = None,
    python_path: str | None = None,
    backend: str = "auto",
    force: bool = False,
) -> bool:
    """Install the MELODI system service for the current OS."""
    if not is_admin(os_type):
        print("❌ ERREUR : Ce script nécessite des droits d'administration (sudo / Administrateur).")
        return False

    if os_type == "linux":
        return install_linux_service(
            port=port,
            service_name=service_name,
            host=host,
            env=env,
            mode=mode,
            user=user,
            python_path=python_path,
            force=force,
        )
    if os_type in ("mac", "darwin"):
        return install_mac_service(
            port=port,
            service_name=service_name,
            host=host,
            env=env,
            mode=mode,
            user=user,
            python_path=python_path,
            force=force,
        )
    if os_type == "windows":
        return install_windows_service(
            port=port,
            service_name=service_name,
            host=host,
            env=env,
            mode=mode,
            python_path=python_path,
            backend=backend,
            force=force,
        )

    print(f"OS not supported: {os_type}")
    return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Install Melodi System Service (Linux, macOS & Windows)")
    parser.add_argument("--host", type=str, default="0.0.0.0", help="Melodi server host")
    parser.add_argument("--port", type=int, default=5000, help="Melodi server port")
    parser.add_argument("--env", type=str, default="prod", help="Melodi environment (prod|dev)")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    parser.add_argument("--mode", type=str, default=None, help="Melodi server mode (central|local)")
    parser.add_argument("--user", type=str, default=None, help="Linux systemd user")
    parser.add_argument("--python", type=str, default=None, help="Override Python executable path")
    parser.add_argument(
        "--backend",
        type=str,
        default="auto",
        choices=["auto", "nssm", "schtasks"],
        help="Windows service backend (auto|nssm|schtasks)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reinstall or update the service if it already exists",
    )
    args, _ = parser.parse_known_args()

    ok = install_service(
        port=args.port,
        service_name=args.service_name,
        host=args.host,
        env=args.env,
        mode=args.mode,
        user=args.user,
        python_path=args.python,
        backend=args.backend,
        force=args.force,
    )
    sys.exit(0 if ok else 1)
