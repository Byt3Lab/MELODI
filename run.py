#!/usr/bin/env python3
"""
MELODI ERP - Centralized Script Runner
Executes scripts located in the 'scripts/' directory.

Usage:
    python run.py --s <script_name> [script_arguments...]
    python run.py -s <script_name> [script_arguments...]
    python run.py <script_name> [script_arguments...]
"""

import sys
import os
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"

def list_available_scripts():
    """Returns a dictionary of script names to their file paths."""
    if not SCRIPTS_DIR.is_dir():
        return {}
    
    scripts = {}
    is_windows = os.name == "nt"
    ext_priority = [".py", ".ps1", ".sh"] if is_windows else [".py", ".sh", ".ps1"]

    for entry in SCRIPTS_DIR.iterdir():
        if entry.is_file() and not entry.name.startswith(("_", ".")):
            stem = entry.stem
            if stem not in scripts:
                scripts[stem] = entry
            else:
                existing_ext = scripts[stem].suffix
                new_ext = entry.suffix
                p_existing = ext_priority.index(existing_ext) if existing_ext in ext_priority else 99
                p_new = ext_priority.index(new_ext) if new_ext in ext_priority else 99
                if p_new < p_existing:
                    scripts[stem] = entry

    return dict(sorted(scripts.items()))

def get_python_executable():
    """Detect virtualenv Python if available, otherwise fallback to sys.executable."""
    if os.name == "nt":
        venv_python = PROJECT_ROOT / "venv" / "Scripts" / "python.exe"
    else:
        venv_python = PROJECT_ROOT / "venv" / "bin" / "python3"
    
    if venv_python.is_file():
        return str(venv_python)
    return sys.executable

def main():
    args = sys.argv[1:]
    script_name = None
    remaining_args = []
    
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("--s", "-s", "--script"):
            if i + 1 < len(args):
                script_name = args[i + 1]
                i += 2
                continue
            else:
                print("❌ Erreur : L'option --s requiert le nom d'un script.")
                sys.exit(1)
        elif arg.startswith("--s=") or arg.startswith("--script="):
            script_name = arg.split("=", 1)[1]
            i += 1
            continue
        elif script_name is None and not arg.startswith("-"):
            # Positionnel de secours si --s n'est pas explicite
            script_name = arg
            i += 1
            continue
        else:
            remaining_args.append(arg)
            i += 1

    available_scripts = list_available_scripts()

    if not script_name:
        print("❌ Erreur : Aucun script spécifié.")
        print("\nUsage : python3 run.py --s <nom_du_script> [arguments...]")
        print("\nScripts disponibles dans 'scripts/' :")
        for s_name, s_path in available_scripts.items():
            print(f"  • {s_name:<25} ({s_path.name})")
        sys.exit(1)

    # Résolution du fichier de script cible
    target_path = None
    
    if script_name in available_scripts:
        target_path = available_scripts[script_name]
    else:
        for ext in [".py", ".sh", ".ps1", ""]:
            candidate = SCRIPTS_DIR / f"{script_name}{ext}"
            if candidate.is_file():
                target_path = candidate
                break

    if not target_path or not target_path.exists():
        print(f"❌ Erreur : Le script '{script_name}' est introuvable dans le dossier '{SCRIPTS_DIR}'.")
        print("\nScripts disponibles dans 'scripts/' :")
        for s_name, s_path in available_scripts.items():
            print(f"  • {s_name:<25} ({s_path.name})")
        sys.exit(1)

    # Préparation de l'environnement PYTHONPATH
    env = os.environ.copy()
    python_path = str(PROJECT_ROOT)
    if "PYTHONPATH" in env and env["PYTHONPATH"]:
        env["PYTHONPATH"] = f"{python_path}:{env['PYTHONPATH']}"
    else:
        env["PYTHONPATH"] = python_path

    # Construction de la commande d'exécution
    python_bin = get_python_executable()
    if target_path.suffix == ".py":
        cmd = [python_bin, str(target_path)] + remaining_args
    elif target_path.suffix == ".sh":
        cmd = ["bash", str(target_path)] + remaining_args
    elif target_path.suffix == ".ps1":
        powershell_bin = "powershell" if os.name == "nt" else "pwsh"
        cmd = [powershell_bin, "-ExecutionPolicy", "Bypass", "-File", str(target_path)] + remaining_args
    else:
        cmd = [str(target_path)] + remaining_args

    print(f"🚀 Exécution du script : {target_path.name} {' '.join(remaining_args)}".strip())
    
    try:
        result = subprocess.run(cmd, env=env)
        sys.exit(result.returncode)
    except KeyboardInterrupt:
        print("\n[!] Interrompu par l'utilisateur.")
        sys.exit(130)
    except Exception as e:
        print(f"❌ Erreur lors de l'exécution du script : {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
