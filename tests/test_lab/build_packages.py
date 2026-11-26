#!/usr/bin/env python3
"""
Génère les paquets ZIP de test pour le laboratoire Docker 3 conteneurs :
- melodi_hub.zip (copié depuis modules/melodi_hub)
- byt3lab_testhub_v1.0.0.zip & byt3lab_testhub_v1.1.0.zip (type_distribution: universal)
- byt3lab_testlocal_v1.0.0.zip & byt3lab_testlocal_v1.1.0.zip (type_distribution: local)
- melodi_core_v0.2.0.zip (mise à jour Core de test avec base/infos.json -> 0.2.0)
"""
import hashlib
import json
import os
import shutil
import tempfile
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
OUT_DIR = Path(__file__).resolve().parent / "packages"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def zip_directory(src_dir: Path, zip_path: Path, arc_prefix: str = "", exclude_dirs=None):
    exclude_dirs = set(exclude_dirs or {".git", "__pycache__", ".pytest_cache", "node_modules"})
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(src_dir):
            dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith(".")]
            for file in files:
                if file.endswith((".pyc", ".pyo")) or file == ".DS_Store":
                    continue
                full_path = Path(root) / file
                rel_path = full_path.relative_to(src_dir)
                arcname = Path(arc_prefix) / rel_path if arc_prefix else rel_path
                zf.write(full_path, arcname.as_posix())


def create_test_module_zip(
    mod_name: str,
    title: str,
    version: str,
    type_distribution: str,
    include_v2: bool,
    out_zip: Path,
):
    with tempfile.TemporaryDirectory() as tmp:
        mod_dir = Path(tmp) / mod_name
        (mod_dir / "migrations").mkdir(parents=True)
        (mod_dir / "langs" / "fr").mkdir(parents=True)
        (mod_dir / "langs" / "en").mkdir(parents=True)

        infos = {
            "name": mod_name,
            "title": title,
            "version": version,
            "description": f"Module de test {mod_name} v{version} ({type_distribution})",
            "author": "Byt3Lab",
            "type_distribution": type_distribution,
            "depends": ["base"],
        }
        (mod_dir / "infos.json").write_text(json.dumps(infos, indent=2), encoding="utf-8")

        (mod_dir / "langs" / "fr" / "messages.json").write_text(
            json.dumps({f"{mod_name}.hello": f"Bonjour depuis {title} v{version}"}, indent=2),
            encoding="utf-8",
        )
        (mod_dir / "langs" / "en" / "messages.json").write_text(
            json.dumps({f"{mod_name}.hello": f"Hello from {title} v{version}"}, indent=2),
            encoding="utf-8",
        )

        prefix = "thub_" if "hub" in mod_name else "tloc_"
        (mod_dir / "prefix_table.txt").write_text(prefix, encoding="utf-8")

        (mod_dir / "migrations" / "v1_init.sql").write_text(
            f"CREATE TABLE IF NOT EXISTS {prefix}items (\n"
            f"    id INTEGER PRIMARY KEY,\n"
            f"    label VARCHAR(120) NOT NULL\n"
            f");\n",
            encoding="utf-8",
        )
        if include_v2:
            (mod_dir / "migrations" / "v2_add_note.sql").write_text(
                f"ALTER TABLE {prefix}items ADD COLUMN note VARCHAR(255);\n",
                encoding="utf-8",
            )

        (mod_dir / "module.py").write_text(
            f'from core.module import ApplicationModule\n\n'
            f'class Module(ApplicationModule):\n'
            f'    def __init__(self, app):\n'
            f'        super().__init__(app, "{mod_name}")\n\n'
            f'    async def setup(self):\n'
            f'        @self.api_router.route("/ping", methods=["GET"])\n'
            f'        async def ping(request, response):\n'
            f'            return response.render_json({{"module": "{mod_name}", "version": "{version}", "status": "ok"}})\n',
            encoding="utf-8",
        )

        zip_directory(mod_dir, out_zip, arc_prefix=mod_name)


def create_core_update_zip(out_zip: Path, new_version: str = "0.2.0"):
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / "melodi_erp"
        stage.mkdir(parents=True)

        for folder in ("core", "base", "scripts"):
            shutil.copytree(
                ROOT_DIR / folder,
                stage / folder,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".git", "node_modules"),
            )

        for root_file in ("main.py", "requirements.txt"):
            src = ROOT_DIR / root_file
            if src.exists():
                shutil.copy2(src, stage / root_file)

        base_infos_path = stage / "base" / "infos.json"
        base_infos = json.loads(base_infos_path.read_text(encoding="utf-8"))
        base_infos["version"] = new_version
        base_infos_path.write_text(json.dumps(base_infos, indent=4), encoding="utf-8")

        zip_directory(stage, out_zip, arc_prefix="melodi_erp")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. melodi_hub.zip
    hub_src = ROOT_DIR / "modules" / "melodi_hub"
    hub_zip = OUT_DIR / "melodi_hub.zip"
    zip_directory(hub_src, hub_zip, arc_prefix="melodi_hub")

    # 2. byt3lab_testhub v1.0.0 & v1.1.0
    thub_v1 = OUT_DIR / "byt3lab_testhub_v1.0.0.zip"
    thub_v2 = OUT_DIR / "byt3lab_testhub_v1.1.0.zip"
    create_test_module_zip("byt3lab_testhub", "Test Hub Module", "1.0.0", "universal", False, thub_v1)
    create_test_module_zip("byt3lab_testhub", "Test Hub Module", "1.1.0", "universal", True, thub_v2)

    # 3. byt3lab_testlocal v1.0.0 & v1.1.0
    tloc_v1 = OUT_DIR / "byt3lab_testlocal_v1.0.0.zip"
    tloc_v2 = OUT_DIR / "byt3lab_testlocal_v1.1.0.zip"
    create_test_module_zip("byt3lab_testlocal", "Test Local Module", "1.0.0", "local", False, tloc_v1)
    create_test_module_zip("byt3lab_testlocal", "Test Local Module", "1.1.0", "local", True, tloc_v2)

    # 4. Core update v0.2.0
    core_zip = OUT_DIR / "melodi_core_v0.2.0.zip"
    create_core_update_zip(core_zip, "0.2.0")

    manifest = {}
    for p in sorted(OUT_DIR.glob("*.zip")):
        manifest[p.name] = {
            "size": p.stat().st_size,
            "sha256": sha256_file(p),
        }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Packages générés dans", OUT_DIR)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
