"""Hardened ZIP extraction helper preventing Zip-Slip (path traversal) and symlink escape."""
from __future__ import annotations

import stat
import zipfile
from pathlib import Path


class ZipSecurityError(ValueError):
    """Raised when a ZIP archive contains unsafe paths (traversal, absolute, or symlinks)."""


def safe_extract_zip(zip_path: str | Path, extract_to: str | Path) -> None:
    """Validate every ZIP entry against Zip-Slip and symlinks before extracting."""
    base_dir = Path(extract_to).resolve()
    base_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            member = info.filename
            # Reject Windows/Unix absolute paths or drive letters
            if member.startswith(("/", "\\")) or (len(member) >= 2 and member[1] == ":"):
                raise ZipSecurityError(f"Chemin absolu interdit dans l'archive : {member}")

            # Reject symlinks embedded in ZIP archives (Unix S_IFLNK = 0o120000)
            unix_mode = info.external_attr >> 16
            if stat.S_ISLNK(unix_mode):
                raise ZipSecurityError(f"Lien symbolique interdit dans l'archive : {member}")

            # Resolve target path and enforce strict containment inside base_dir
            target = (base_dir / member).resolve()
            if not target.is_relative_to(base_dir):
                raise ZipSecurityError(f"Chemin interdit (Zip-Slip) détecté dans l'archive : {member}")

        zf.extractall(base_dir)
