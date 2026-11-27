#!/usr/bin/env python3
import os
import sys
import json
import time
import argparse
import zipfile
from pathlib import Path
import requests

# Base exclusions (file or folder names)
EXCLUDED_NAMES = {
    "__pycache__",
    ".git",
    ".gitignore",
    ".gitattributes",
    ".gitmodules",
    ".github",
    ".vscode",
    ".VSCodeCounter",
    ".pytest_cache",
    "venv",
    ".venv",
    "env",
    "node_modules",
    "dist",
    ".DS_Store",
    "Thumbs.db",
}

# Excluded file extensions
EXCLUDED_EXTENSIONS = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".log",
}

# Extensions sources exclues du code MELODI ERP lors du packaging de distribution (seuls les .js et .css compilés sont livrés)
MELODI_SOURCE_EXCLUDED_EXTENSIONS = {
    ".ts",
    ".scss",
}

# Répertoires réservés aux bibliothèques externes protégées (aucune exclusion de source ou typage)
EXTERNAL_LIB_DIR_NAMES = {
    "libs",
    "lib",
    "melodiJS",
    "vendor",
    "vendors",
}


def is_external_lib(path: Path) -> bool:
    """
    Vérifie si le fichier se trouve dans un dossier réservé aux bibliothèques externes
    (ex: static/libs/..., static/lib/..., melodiJS/...).
    """
    return any(part in EXTERNAL_LIB_DIR_NAMES for part in path.parts)

# Config files or patterns to exclude from core distribution (instance specific runtime data/credentials)
EXCLUDED_CONFIG_FILES = {
    "db_conf.json",
    "install.lock",
    "secret_key.txt",
    "jwt_secret_key.txt",
    "env.txt",
    "port.txt",
    "requirements.hash",
    "infos_org.json",
}


def is_config_file_excluded(filename: str) -> bool:
    name_lower = filename.lower()
    if name_lower in EXCLUDED_CONFIG_FILES:
        return True
    if name_lower.endswith(".config"):
        return True
    if "copy" in name_lower or "copie" in name_lower:
        return True
    if name_lower.startswith("db_conf") or name_lower.startswith("install") or name_lower.startswith("core_"):
        return True
    if name_lower.endswith("_log.txt") or name_lower.endswith(".log"):
        return True
    return False


def is_excluded(path: Path, root_dir: Path) -> bool:
    try:
        rel_path = path.relative_to(root_dir)
    except ValueError:
        rel_path = path

    for part in rel_path.parts:
        if part in EXCLUDED_NAMES or part.startswith(".git"):
            return True

    if path.is_file():
        suffix = path.suffix.lower()
        if suffix in EXCLUDED_EXTENSIONS:
            return True

        # Exclure les fichiers sources .ts et .scss propres à MELODI ERP
        if suffix in MELODI_SOURCE_EXCLUDED_EXTENSIONS:
            # Ne pas exclure si le fichier appartient à une bibliothèque externe protégée (libs/ ou melodiJS)
            if not is_external_lib(path):
                return True

    return False


def load_build_json(root_dir: Path) -> dict:
    build_json_path = root_dir / "build.json"
    if build_json_path.exists():
        try:
            with open(build_json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception as e:
            print(f"[BUILD WARNING] Impossible de lire {build_json_path}: {e}")
    return {}


def obfuscate_zip_file(zip_path: Path, obfuscate_config: dict) -> bool:
    if not isinstance(obfuscate_config, dict):
        return False

    url_api = obfuscate_config.get("url_api", "http://localhost:4000").rstrip("/")
    method = obfuscate_config.get("method", "pyarmor")
    options = obfuscate_config.get("options")

    if not zip_path.exists():
        print(f"[OBFUSCATE ERROR] Fichier ZIP introuvable: {zip_path}")
        return False

    print(f"[OBFUSCATE] Envoi de '{zip_path.name}' vers l'API d'obfuscation ({url_api}/api/v1/obfuscate) [Méthode: {method}]...")

    try:
        with open(zip_path, "rb") as f:
            files = {"file": (zip_path.name, f, "application/zip")}
            data = {"method": method}
            if options:
                if isinstance(options, (list, dict)):
                    data["options"] = json.dumps(options)
                else:
                    data["options"] = str(options)

            response = requests.post(f"{url_api}/api/v1/obfuscate", files=files, data=data, timeout=30)

        if response.status_code != 202:
            try:
                err_msg = response.json().get("error", response.text)
            except Exception:
                err_msg = response.text
            print(f"[OBFUSCATE ERROR] Échec de la soumission ({response.status_code}): {err_msg}")
            return False

        res_data = response.json()
        tracking_code = res_data.get("tracking_code")
        if not tracking_code:
            print("[OBFUSCATE ERROR] Aucun tracking_code retourné par l'API.")
            return False

        print(f"[OBFUSCATE] Demande acceptée. Code de suivi: {tracking_code}. Traitement en cours...")

        status_url = f"{url_api}/api/v1/status/{tracking_code}"
        max_attempts = 150
        for _ in range(max_attempts):
            time.sleep(2)
            try:
                st_res = requests.get(status_url, timeout=15)
                if st_res.status_code == 200:
                    st_data = st_res.json()
                    current_status = st_data.get("status")

                    if current_status == "completed":
                        download_path = st_data.get("download_url")
                        if not download_path:
                            print("[OBFUSCATE ERROR] Statut 'completed' sans 'download_url'.")
                            return False

                        download_url = f"{url_api}{download_path}" if download_path.startswith("/") else download_path
                        print(f"[OBFUSCATE] Traitement terminé ! Téléchargement de l'archive obfusquée depuis {download_url}...")

                        dl_res = requests.get(download_url, timeout=60)
                        if dl_res.status_code == 200:
                            with open(zip_path, "wb") as f_out:
                                f_out.write(dl_res.content)
                            print(f"[OBFUSCATE SUCCESS] Archive obfusquée enregistrée avec succès: {zip_path}")
                            return True
                        else:
                            print(f"[OBFUSCATE ERROR] Échec du téléchargement ({dl_res.status_code})")
                            return False

                    elif current_status == "failed":
                        err_detail = st_data.get("error", "Erreur inconnue")
                        print(f"[OBFUSCATE ERROR] L'obfuscation a échoué: {err_detail}")
                        return False
                    else:
                        print(f"[OBFUSCATE] Statut actuel: {current_status}...")
                else:
                    print(f"[OBFUSCATE WARNING] Réponse statut inattendue ({st_res.status_code})")
            except Exception as poll_err:
                print(f"[OBFUSCATE WARNING] Erreur réseau lors du polling: {poll_err}")

        print("[OBFUSCATE ERROR] Timeout atteint lors du suivi de l'obfuscation.")
        return False

    except Exception as e:
        print(f"[OBFUSCATE ERROR] Exception lors de la communication avec l'API d'obfuscation: {e}")
        return False



def get_module_version(module_dir: Path) -> str:
    infos_file = module_dir / "infos.json"
    if infos_file.exists():
        try:
            with open(infos_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "version" in data and data["version"]:
                    return str(data["version"]).strip()
        except Exception as e:
            print(f"[BUILD WARNING] Impossible de lire {infos_file}: {e}")
    return "1.0.0"


def get_core_version(root_dir: Path) -> str:
    infos_file = root_dir / "base" / "infos.json"
    if infos_file.exists():
        try:
            with open(infos_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "version" in data and data["version"]:
                    return str(data["version"]).strip()
        except Exception as e:
            print(f"[BUILD WARNING] Impossible de lire {infos_file}: {e}")
    return "0.1.0"


def build_module(module_name: str, root_dir: Path, dist_dir: Path, skip_obfuscate: bool = False):
    # Search module inside modules/ or root level if module_name == 'base'
    if (root_dir / "modules" / module_name).is_dir():
        module_dir = root_dir / "modules" / module_name
    elif (root_dir / module_name).is_dir():
        module_dir = root_dir / module_name
    else:
        print(f"[BUILD ERROR] Module '{module_name}' introuvable dans modules/ ou à la racine.")
        sys.exit(1)

    version = get_module_version(module_dir)
    zip_filename = f"{module_name}_{version}.zip"
    zip_path = dist_dir / zip_filename

    print(f"[BUILD] Compilations du module '{module_name}' (v{version})...")

    module_config = load_build_json(module_dir)
    file_count = 0
    zip_root = Path(module_name)

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        if module_config and ("includes_dirs" in module_config or "includes_files" in module_config):
            include_dirs = module_config.get("includes_dirs", [])
            include_files = module_config.get("includes_files", [])

            # 1. Include root files specified in module build.json
            for filename in include_files:
                file_path = module_dir / filename
                if file_path.exists() and file_path.is_file():
                    if not is_excluded(file_path, module_dir):
                        arcname = zip_root / filename
                        zipf.write(file_path, arcname=str(arcname))
                        file_count += 1

            # 2. Include subdirectories specified in module build.json
            for dir_name in include_dirs:
                target_dir = module_dir / dir_name
                if not target_dir.exists() or not target_dir.is_dir():
                    continue

                for file_path in target_dir.rglob("*"):
                    if is_excluded(file_path, module_dir):
                        continue
                    if file_path.is_file():
                        rel_path = file_path.relative_to(module_dir)
                        arcname = zip_root / rel_path
                        zipf.write(file_path, arcname=str(arcname))
                        file_count += 1
        else:
            for file_path in module_dir.rglob("*"):
                if is_excluded(file_path, module_dir):
                    continue
                if file_path.is_file():
                    rel_in_module = file_path.relative_to(module_dir)
                    arcname = zip_root / rel_in_module
                    zipf.write(file_path, arcname=str(arcname))
                    file_count += 1

    print(f"[BUILD SUCCESS] Archive module créée avec succès: {zip_path} ({file_count} fichiers)")

    if not skip_obfuscate and module_config and "obfuscate" in module_config:
        obfuscate_zip_file(zip_path, module_config["obfuscate"])


def build_core(root_dir: Path, dist_dir: Path, skip_obfuscate: bool = False):
    version = get_core_version(root_dir)
    zip_filename = f"melodi_{version}.zip"
    zip_path = dist_dir / zip_filename

    print(f"[BUILD] Compilations du Core ERP MELODI (v{version})...")

    build_config = load_build_json(root_dir)

    default_include_dirs = ["core", "base", "scripts"]
    default_include_files = [
        "main.py",
        "requirements.txt",
        "Dockerfile",
        "docker-compose.yml",
        "docker-compose-postgres.yml",
        "docker-compose-redis.yml",
        "start.sh",
        "start.ps1",
        "stop.sh",
        "stop.ps1",
        "restart.sh",
        "restart.ps1",
        "install.sh",
        "install.ps1",
        "delete_service.sh",
        "delete_service.ps1",
        "install_service.sh",
        "install_service.ps1",
        "install_postgresql.sh",
        "install_postgresql.ps1",
        "stop_sidecar.sh",
        "stop_sidecar.ps1",
    ]

    include_dirs = build_config.get("includes_dirs", default_include_dirs)
    include_files = build_config.get("includes_files", default_include_files)

    file_count = 0
    zip_root = Path("melodi")

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zipf:
        # 1. Include root files
        for filename in include_files:
            file_path = root_dir / filename
            if file_path.exists() and file_path.is_file():
                if not is_excluded(file_path, root_dir):
                    arcname = zip_root / filename
                    zipf.write(file_path, arcname=str(arcname))
                    file_count += 1

        # 2. Include directory trees
        for dir_name in include_dirs:
            target_dir = root_dir / dir_name
            if not target_dir.exists() or not target_dir.is_dir():
                continue

            for file_path in target_dir.rglob("*"):
                if is_excluded(file_path, root_dir):
                    continue

                if dir_name == "config" and is_config_file_excluded(file_path.name):
                    continue

                if dir_name == "modules" and file_path.suffix.lower() == ".zip":
                    continue

                if file_path.is_file():
                    rel_path = file_path.relative_to(root_dir)
                    arcname = zip_root / rel_path
                    zipf.write(file_path, arcname=str(arcname))
                    file_count += 1

    print(f"[BUILD SUCCESS] Archive Core ERP créée avec succès: {zip_path} ({file_count} fichiers)")

    if not skip_obfuscate and build_config and "obfuscate" in build_config:
        obfuscate_zip_file(zip_path, build_config["obfuscate"])


def main():
    parser = argparse.ArgumentParser(description="Outil de build de MELODI ERP et de ses modules")
    parser.add_argument("--mod", "-m", type=str, help="Nom du module à compiler (ex: melodi_treasury)")
    parser.add_argument("--core", "-c", action="store_true", help="Compiler le paquet MELODI Core ERP")
    parser.add_argument("--outdir", "-o", type=str, default=None, help="Dossier de sortie (par défaut: dist)")
    parser.add_argument("--no-obfuscate", action="store_true", help="Ignorer l'obfuscation automatique du code généré")

    args = parser.parse_args()

    if not args.mod and not args.core:
        parser.print_help()
        print("\n[BUILD ERROR] Veuillez spécifier --mod <nom_module> ou --core")
        sys.exit(1)

    root_dir = Path(__file__).resolve().parent.parent
    dist_dir = Path(args.outdir) if args.outdir else root_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    if args.mod:
        build_module(args.mod, root_dir, dist_dir, skip_obfuscate=args.no_obfuscate)
    elif args.core:
        build_core(root_dir, dist_dir, skip_obfuscate=args.no_obfuscate)


if __name__ == "__main__":
    main()

