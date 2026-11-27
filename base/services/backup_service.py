from __future__ import annotations

import asyncio
import gzip
import hashlib
import json
import os
import re
import shutil
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from core import PATH_DIR_RACINE

_SAFE_NAME_RE = re.compile(r"^[a-zA-Z0-9_\-]+$")
_CORE_ROOT_EXCLUDE_DIRS = {
    "__pycache__", ".git", "node_modules", ".pytest_cache",
    "venv", ".venv", "env", "dist", "storage", "config", "modules", "vendor",
    "test_storage", ".VSCodeCounter", ".vscode", ".github", ".agents",
}
_EXCLUDE_DIRS = {"__pycache__", ".git", "node_modules", ".pytest_cache", "venv", ".venv"}
_EXCLUDE_EXTS = {".pyc", ".pyo", ".pyd", ".log"}
_EXCLUDE_FILES = {".DS_Store", "Thumbs.db", "melodi_launcher.log"}


class BackupService:
    """Service de sauvegarde de versions (modules, core, base de données) et de rollback/roll-forward."""

    def __init__(self, app=None, root_dir: str | Path | None = None):
        self.app = app
        cfg_root = getattr(getattr(app, "config", None), "PATH_DIR_RACINE", None) if app else None
        self.root_dir = Path(root_dir or cfg_root or PATH_DIR_RACINE).resolve()
        self.backups_root = self.root_dir / "storage" / "backups" / "versions"
        self.backups_root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _sanitize_name(name: str) -> str:
        if not name or not _SAFE_NAME_RE.match(name):
            raise ValueError(f"Nom cible invalide : {name!r}")
        return name

    @staticmethod
    def _sha256_file(path: Path) -> str:
        h = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()

    @staticmethod
    def _now_stamp() -> tuple[str, str]:
        import uuid
        now = datetime.now(timezone.utc)
        return f"{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}", now.isoformat()

    def _read_module_version(self, module_name: str) -> str:
        infos_path = self.root_dir / "modules" / module_name / "infos.json"
        if infos_path.is_file():
            try:
                data = json.loads(infos_path.read_text(encoding="utf-8"))
                return str(data.get("version") or "0.0.0")
            except Exception:
                pass
        return "0.0.0"

    def _read_core_version(self) -> str:
        for candidate in (
            self.root_dir / "base" / "infos.json",
            self.root_dir / "core" / "infos.json",
            self.root_dir / "package.json",
        ):
            if candidate.is_file():
                try:
                    data = json.loads(candidate.read_text(encoding="utf-8"))
                    if data.get("version"):
                        return str(data["version"])
                except Exception:
                    pass
        return "0.1.0"

    def _zip_directory(self, source_dir: Path, zip_path: Path, arc_prefix: str = "") -> None:
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(source_dir):
                dirs[:] = [d for d in dirs if d not in _EXCLUDE_DIRS]
                root_path = Path(root)
                for fname in files:
                    fpath = root_path / fname
                    if fpath.suffix in _EXCLUDE_EXTS:
                        continue
                    rel = fpath.relative_to(source_dir)
                    arcname = str(Path(arc_prefix) / rel) if arc_prefix else str(rel)
                    zf.write(fpath, arcname=arcname)

    def _get_target_dir(self, target_type: str, target_name: str) -> Path:
        if target_type == "module":
            safe = self._sanitize_name(target_name)
            return self.backups_root / "modules" / safe
        if target_type == "core":
            return self.backups_root / "core"
        if target_type == "database":
            return self.backups_root / "database"
        raise ValueError(f"Type de sauvegarde inconnu : {target_type!r}")

    def _write_manifest(self, manifest_path: Path, manifest: dict[str, Any]) -> None:
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    def _find_manifest_path(self, backup_id: str) -> Path | None:
        safe_id = self._sanitize_name(backup_id)
        for p in self.backups_root.rglob(f"{safe_id}.manifest.json"):
            if p.is_file():
                return p
        return None

    async def create_module_backup(
        self,
        module_name: str,
        note: str = "",
        include_db: bool = False,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        safe_name = self._sanitize_name(module_name)
        mod_dir = self.root_dir / "modules" / safe_name
        if not mod_dir.is_dir():
            raise FileNotFoundError(f"Module introuvable : {safe_name}")

        version = self._read_module_version(safe_name)
        stamp, iso_ts = self._now_stamp()
        clean_ver = re.sub(r"[^a-zA-Z0-9_\-]", "_", version)
        backup_id = f"mod_{safe_name}_v{clean_ver}_{stamp}"

        dest_dir = self._get_target_dir("module", safe_name)
        dest_dir.mkdir(parents=True, exist_ok=True)
        archive_path = dest_dir / f"{backup_id}.zip"
        manifest_path = dest_dir / f"{backup_id}.manifest.json"

        await asyncio.to_thread(self._zip_directory, mod_dir, archive_path, safe_name)
        sha256 = await asyncio.to_thread(self._sha256_file, archive_path)

        linked_db_id = None
        if include_db:
            db_res = await self.create_database_backup(
                note=f"BDD liée à {safe_name} v{version}" + (f" ({note})" if note else ""),
                created_by=created_by,
            )
            linked_db_id = db_res["backup_id"]

        manifest = {
            "backup_id": backup_id,
            "target_type": "module",
            "target_name": safe_name,
            "version": version,
            "filename": archive_path.name,
            "size_bytes": archive_path.stat().st_size,
            "sha256": sha256,
            "note": note or "",
            "created_at": iso_ts,
            "created_by": created_by or "system",
            "pinned": False,
            "linked_db_backup_id": linked_db_id,
        }
        self._write_manifest(manifest_path, manifest)
        self.enforce_retention("module", safe_name, keep=10)
        return manifest

    def _zip_core_bundle(self, zip_path: Path) -> None:
        """Archive l'ensemble du Core MELODI (core/, base/, scripts/ et fichiers racines utiles)."""
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # 1. Dossiers du Core (core, base, scripts)
            for dir_name in ("core", "base", "scripts"):
                src_dir = self.root_dir / dir_name
                if not src_dir.is_dir():
                    continue
                for root, dirs, files in os.walk(src_dir):
                    dirs[:] = [d for d in dirs if d not in _EXCLUDE_DIRS and not d.startswith(".git")]
                    root_path = Path(root)
                    for fname in files:
                        if fname in _EXCLUDE_FILES:
                            continue
                        fpath = root_path / fname
                        if fpath.suffix in _EXCLUDE_EXTS:
                            continue
                        rel = fpath.relative_to(self.root_dir)
                        zf.write(fpath, arcname=str(rel))

            # 2. Fichiers à la racine (en ignorant les éléments indésirables)
            for item in self.root_dir.iterdir():
                if not item.is_file():
                    continue
                if item.name in _EXCLUDE_FILES or item.name in _CORE_ROOT_EXCLUDE_DIRS:
                    continue
                if item.name.startswith(".env") and item.name != ".env_example":
                    continue
                if item.suffix in _EXCLUDE_EXTS:
                    continue
                zf.write(item, arcname=item.name)

    async def create_core_backup(
        self,
        note: str = "",
        include_db: bool = False,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        core_dir = self.root_dir / "core"
        if not core_dir.is_dir():
            raise FileNotFoundError("Répertoire core/ introuvable.")

        version = self._read_core_version()
        stamp, iso_ts = self._now_stamp()
        clean_ver = re.sub(r"[^a-zA-Z0-9_\-]", "_", version)
        backup_id = f"core_v{clean_ver}_{stamp}"

        dest_dir = self._get_target_dir("core", "core")
        dest_dir.mkdir(parents=True, exist_ok=True)
        archive_path = dest_dir / f"{backup_id}.zip"
        manifest_path = dest_dir / f"{backup_id}.manifest.json"

        await asyncio.to_thread(self._zip_core_bundle, archive_path)
        sha256 = await asyncio.to_thread(self._sha256_file, archive_path)

        linked_db_id = None
        if include_db:
            db_res = await self.create_database_backup(
                note=f"BDD liée au Core v{version}" + (f" ({note})" if note else ""),
                created_by=created_by,
            )
            linked_db_id = db_res["backup_id"]

        manifest = {
            "backup_id": backup_id,
            "target_type": "core",
            "target_name": "core",
            "version": version,
            "filename": archive_path.name,
            "size_bytes": archive_path.stat().st_size,
            "sha256": sha256,
            "note": note or "",
            "created_at": iso_ts,
            "created_by": created_by or "system",
            "pinned": False,
            "linked_db_backup_id": linked_db_id,
        }
        self._write_manifest(manifest_path, manifest)
        self.enforce_retention("core", "core", keep=10)
        return manifest

    def _get_db_credentials(self) -> dict[str, str]:
        cfg = getattr(self.app, "config", None) if self.app else None
        db_conf: dict[str, Any] = {}
        if cfg and getattr(cfg, "db_config", None):
            db_conf = dict(cfg.db_config)
        else:
            conf_file = self.root_dir / "config" / "core_db_conf.config"
            if conf_file.is_file():
                try:
                    db_conf = json.loads(conf_file.read_text(encoding="utf-8"))
                except Exception:
                    db_conf = {}

        return {
            "host": str(db_conf.get("db_host") or getattr(cfg, "DB_HOST", None) or "127.0.0.1"),
            "port": str(db_conf.get("db_port") or getattr(cfg, "DB_PORT", None) or "5432"),
            "user": str(db_conf.get("db_user") or getattr(cfg, "DB_USER", None) or "postgres"),
            "password": str(db_conf.get("db_password") or getattr(cfg, "DB_PASSWORD", None) or ""),
            "name": str(db_conf.get("db_name") or getattr(cfg, "DB_NAME", None) or "melodi"),
        }

    def _is_sqlite(self) -> tuple[bool, Path]:
        cfg = getattr(self.app, "config", None) if self.app else None
        provider = str(getattr(cfg, "DB_PROVIDER", "") or "").lower()
        server_mode = str(getattr(cfg, "SERVER_MODE", "") or "").lower()
        if provider == "sqlite" or server_mode == "local":
            db_path = Path(getattr(cfg, "SQLITE_DB_PATH", None) or (self.root_dir / "storage" / "melodi_local.db"))
            return True, db_path
        return False, Path()

    async def create_database_backup(
        self,
        note: str = "",
        created_by: str | None = None,
    ) -> dict[str, Any]:
        is_sqlite, sqlite_path = self._is_sqlite()
        stamp, iso_ts = self._now_stamp()

        if is_sqlite:
            if not sqlite_path.is_file():
                raise FileNotFoundError(f"Base SQLite introuvable : {sqlite_path}")
            import sqlite3
            db_label = sqlite_path.stem
            backup_id = f"db_{db_label}_{stamp}"
            dest_dir = self._get_target_dir("database", db_label)
            dest_dir.mkdir(parents=True, exist_ok=True)
            archive_path = dest_dir / f"{backup_id}.db.gz"
            manifest_path = dest_dir / f"{backup_id}.manifest.json"

            def _backup_sqlite():
                with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
                    tmp_db = Path(tmp.name)
                try:
                    src_conn = sqlite3.connect(str(sqlite_path))
                    dst_conn = sqlite3.connect(str(tmp_db))
                    try:
                        src_conn.backup(dst_conn)
                    finally:
                        dst_conn.close()
                        src_conn.close()
                    with tmp_db.open("rb") as f_in, gzip.open(archive_path, "wb") as gz_out:
                        shutil.copyfileobj(f_in, gz_out)
                finally:
                    tmp_db.unlink(missing_ok=True)

            await asyncio.to_thread(_backup_sqlite)
            sha256 = await asyncio.to_thread(self._sha256_file, archive_path)
            manifest = {
                "backup_id": backup_id,
                "target_type": "database",
                "target_name": db_label,
                "db_provider": "sqlite",
                "version": stamp,
                "filename": archive_path.name,
                "size_bytes": archive_path.stat().st_size,
                "sha256": sha256,
                "note": note or "",
                "created_at": iso_ts,
                "created_by": created_by or "system",
                "pinned": False,
                "linked_db_backup_id": None,
            }
            self._write_manifest(manifest_path, manifest)
            self.enforce_retention("database", db_label, keep=10)
            return manifest

        pg_dump = shutil.which("pg_dump")
        if not pg_dump:
            raise RuntimeError("L'utilitaire 'pg_dump' est introuvable sur le serveur.")

        creds = self._get_db_credentials()
        safe_db = re.sub(r"[^a-zA-Z0-9_\-]", "_", creds["name"])
        backup_id = f"db_{safe_db}_{stamp}"

        dest_dir = self._get_target_dir("database", creds["name"])
        dest_dir.mkdir(parents=True, exist_ok=True)
        archive_path = dest_dir / f"{backup_id}.sql.gz"
        manifest_path = dest_dir / f"{backup_id}.manifest.json"

        env = os.environ.copy()
        if creds["password"]:
            env["PGPASSWORD"] = creds["password"]

        proc = await asyncio.create_subprocess_exec(
            pg_dump,
            "-h", creds["host"],
            "-p", creds["port"],
            "-U", creds["user"],
            "--clean",
            "--if-exists",
            "--no-owner",
            "--no-privileges",
            creds["name"],
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            err_msg = stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"Échec de pg_dump (code {proc.returncode}) : {err_msg}")

        def _write_gz():
            with gzip.open(archive_path, "wb") as gz:
                gz.write(stdout)

        await asyncio.to_thread(_write_gz)
        sha256 = await asyncio.to_thread(self._sha256_file, archive_path)

        manifest = {
            "backup_id": backup_id,
            "target_type": "database",
            "target_name": creds["name"],
            "version": stamp,
            "filename": archive_path.name,
            "size_bytes": archive_path.stat().st_size,
            "sha256": sha256,
            "note": note or "",
            "created_at": iso_ts,
            "created_by": created_by or "system",
            "pinned": False,
            "linked_db_backup_id": None,
        }
        self._write_manifest(manifest_path, manifest)
        self.enforce_retention("database", creds["name"], keep=10)
        return manifest

    def list_backups(
        self,
        target_type: str | None = None,
        target_name: str | None = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        if not self.backups_root.exists():
            return results

        for mpath in self.backups_root.rglob("*.manifest.json"):
            try:
                data = json.loads(mpath.read_text(encoding="utf-8"))
            except Exception:
                continue
            if target_type and data.get("target_type") != target_type:
                continue
            if target_name and data.get("target_name") != target_name:
                continue
            archive_file = mpath.parent / str(data.get("filename") or "")
            data["exists"] = archive_file.is_file()
            results.append(data)

        results.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        return results

    def get_backup_file_path(self, backup_id: str) -> tuple[Path, dict[str, Any]]:
        mpath = self._find_manifest_path(backup_id)
        if not mpath:
            raise FileNotFoundError(f"Sauvegarde introuvable : {backup_id}")
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        archive_path = (mpath.parent / manifest["filename"]).resolve()
        if not archive_path.is_file() or not str(archive_path).startswith(str(self.backups_root)):
            raise FileNotFoundError(f"Fichier d'archive introuvable pour {backup_id}")
        return archive_path, manifest

    def toggle_pin(self, backup_id: str) -> dict[str, Any]:
        mpath = self._find_manifest_path(backup_id)
        if not mpath:
            raise FileNotFoundError(f"Sauvegarde introuvable : {backup_id}")
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        manifest["pinned"] = not bool(manifest.get("pinned", False))
        self._write_manifest(mpath, manifest)
        return manifest

    def delete_backup(self, backup_id: str, force: bool = False) -> bool:
        mpath = self._find_manifest_path(backup_id)
        if not mpath:
            raise FileNotFoundError(f"Sauvegarde introuvable : {backup_id}")
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        if manifest.get("pinned") and not force:
            raise PermissionError("Impossible de supprimer une sauvegarde épinglée. Désépinglez-la d'abord.")
        archive_path = mpath.parent / str(manifest.get("filename") or "")
        if archive_path.is_file():
            archive_path.unlink()
        mpath.unlink()
        return True

    def enforce_retention(self, target_type: str, target_name: str, keep: int = 10) -> int:
        items = self.list_backups(target_type=target_type, target_name=target_name)
        unpinned = [b for b in items if not b.get("pinned")]
        deleted = 0
        for old in unpinned[keep:]:
            try:
                self.delete_backup(old["backup_id"], force=False)
                deleted += 1
            except Exception:
                pass
        return deleted

    def _safe_extract_zip(self, zip_path: Path, extract_to: Path) -> None:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for member in zf.namelist():
                target = (extract_to / member).resolve()
                if not str(target).startswith(str(extract_to.resolve())):
                    raise ValueError(f"Chemin interdit détecté dans l'archive : {member}")
            zf.extractall(extract_to)

    async def restore_backup(
        self,
        backup_id: str,
        create_safety_backup: bool = True,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        archive_path, manifest = self.get_backup_file_path(backup_id)

        # 1. Vérification d'intégrité SHA-256
        actual_sha = await asyncio.to_thread(self._sha256_file, archive_path)
        expected_sha = manifest.get("sha256")
        if expected_sha and actual_sha != expected_sha:
            raise ValueError("Échec de la vérification d'intégrité SHA-256 : l'archive est corrompue.")

        target_type = manifest["target_type"]
        target_name = manifest["target_name"]
        safety_backup_id = None

        # 2. Sauvegarde de sécurité de l'état courant (permet aussi le roll-forward)
        if create_safety_backup:
            safety_note = f"Auto-sauvegarde avant restauration de {backup_id}"
            if target_type == "module" and (self.root_dir / "modules" / target_name).is_dir():
                s_res = await self.create_module_backup(target_name, note=safety_note, created_by=created_by)
                safety_backup_id = s_res["backup_id"]
            elif target_type == "core" and (self.root_dir / "core").is_dir():
                s_res = await self.create_core_backup(note=safety_note, created_by=created_by)
                safety_backup_id = s_res["backup_id"]
            elif target_type == "database":
                s_res = await self.create_database_backup(note=safety_note, created_by=created_by)
                safety_backup_id = s_res["backup_id"]

        # 3. Restauration
        if target_type == "module":
            dest_dir = self.root_dir / "modules" / target_name
            expected_subdir = target_name

            def _apply_module_restore():
                with tempfile.TemporaryDirectory(prefix="melodi_restore_") as tmp:
                    tmp_path = Path(tmp)
                    self._safe_extract_zip(archive_path, tmp_path)
                    extracted_src = tmp_path / expected_subdir
                    if not extracted_src.is_dir():
                        extracted_src = tmp_path
                    git_backup = None
                    git_dir = dest_dir / ".git"
                    if git_dir.is_dir():
                        git_backup = tmp_path / "_preserved_git"
                        shutil.move(str(git_dir), str(git_backup))
                    if dest_dir.exists():
                        shutil.rmtree(dest_dir)
                    shutil.copytree(extracted_src, dest_dir)
                    if git_backup and git_backup.is_dir():
                        shutil.move(str(git_backup), str(dest_dir / ".git"))

            await asyncio.to_thread(_apply_module_restore)
            return {
                "success": True,
                "target_type": target_type,
                "target_name": target_name,
                "restored_version": manifest.get("version"),
                "safety_backup_id": safety_backup_id,
                "requires_restart": True,
                "message": f"{target_name} restauré vers la version {manifest.get('version')}. Un redémarrage du serveur est recommandé.",
            }

        if target_type == "core":
            def _apply_core_restore():
                with tempfile.TemporaryDirectory(prefix="melodi_core_restore_") as tmp:
                    tmp_path = Path(tmp)
                    self._safe_extract_zip(archive_path, tmp_path)
                    src_root = tmp_path / "melodi" if (tmp_path / "melodi" / "core").is_dir() else tmp_path

                    # Nouveau format complet (core/, base/, scripts/, fichiers racines)
                    if (src_root / "core").is_dir() and (src_root / "base").is_dir():
                        for dname in ("core", "base", "scripts"):
                            src_d = src_root / dname
                            if not src_d.is_dir():
                                continue
                            dest_d = self.root_dir / dname
                            if dest_d.exists():
                                shutil.rmtree(dest_d)
                            shutil.copytree(src_d, dest_d)
                        for item in src_root.iterdir():
                            if item.is_file():
                                shutil.copy2(item, self.root_dir / item.name)
                    else:
                        # Rétrocompatibilité avec les anciennes sauvegardes core/-only
                        extracted_src = src_root / "core" if (src_root / "core").is_dir() else src_root
                        dest_core = self.root_dir / "core"
                        if dest_core.exists():
                            shutil.rmtree(dest_core)
                        shutil.copytree(extracted_src, dest_core)

            await asyncio.to_thread(_apply_core_restore)
            return {
                "success": True,
                "target_type": "core",
                "target_name": "core",
                "restored_version": manifest.get("version"),
                "safety_backup_id": safety_backup_id,
                "requires_restart": True,
                "message": f"Core MELODI restauré vers la version {manifest.get('version')}. Un redémarrage du serveur est recommandé.",
            }

        if target_type == "database":
            is_sqlite, sqlite_path = self._is_sqlite()
            if is_sqlite or manifest.get("db_provider") == "sqlite":
                def _restore_sqlite():
                    raw_bytes = gzip.open(archive_path, "rb").read()
                    if not raw_bytes.startswith(b"SQLite format 3\x00"):
                        raise ValueError("L'archive ne contient pas une base SQLite valide.")
                    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
                    tmp_target = sqlite_path.with_suffix(".db.restore_tmp")
                    tmp_target.write_bytes(raw_bytes)
                    os.replace(tmp_target, sqlite_path)
                    # Supprimer les journaux WAL/SHM obsolètes afin d'éviter la réapplication de l'ancien état
                    for suffix in ("-wal", "-shm"):
                        wal_file = Path(f"{sqlite_path}{suffix}")
                        if wal_file.exists():
                            try:
                                wal_file.unlink()
                            except OSError:
                                pass

                await asyncio.to_thread(_restore_sqlite)
                return {
                    "success": True,
                    "target_type": "database",
                    "target_name": sqlite_path.stem,
                    "restored_version": manifest.get("version"),
                    "safety_backup_id": safety_backup_id,
                    "requires_restart": True,
                    "message": f"Base de données SQLite '{sqlite_path.name}' restaurée avec succès.",
                }
            psql = shutil.which("psql")
            if not psql:
                raise RuntimeError("L'utilitaire 'psql' est introuvable sur le serveur.")
            creds = self._get_db_credentials()
            env = os.environ.copy()
            if creds["password"]:
                env["PGPASSWORD"] = creds["password"]

            sql_bytes = await asyncio.to_thread(lambda: gzip.open(archive_path, "rb").read())
            proc = await asyncio.create_subprocess_exec(
                psql,
                "-h", creds["host"],
                "-p", creds["port"],
                "-U", creds["user"],
                "-d", creds["name"],
                "-v", "ON_ERROR_STOP=0",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            _, stderr = await proc.communicate(input=sql_bytes)
            if proc.returncode != 0:
                err_msg = stderr.decode("utf-8", errors="replace").strip()
                raise RuntimeError(f"Échec de la restauration PostgreSQL (code {proc.returncode}) : {err_msg}")

            return {
                "success": True,
                "target_type": "database",
                "target_name": creds["name"],
                "restored_version": manifest.get("version"),
                "safety_backup_id": safety_backup_id,
                "requires_restart": True,
                "message": f"Base de données '{creds['name']}' restaurée avec succès.",
            }

        raise ValueError(f"Type de restauration non pris en charge : {target_type}")
