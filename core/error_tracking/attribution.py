from __future__ import annotations

import hashlib
import re
import secrets
import traceback
from typing import Any

from .scrubber import normalize_path

_MODULE_PATH_RE = re.compile(r"(?:^|/)modules/([a-z][a-z0-9]*_[a-z][a-z0-9_]*)/")
_BASE_PATH_RE = re.compile(r"(?:^|/)base/")
_CORE_PATH_RE = re.compile(r"(?:^|/)core/")


def generate_error_id() -> str:
    """Génère un identifiant court de corrélation support (ex: ERR-7F3A9C2B)."""
    return f"ERR-{secrets.token_hex(4).upper()}"


def extract_origin_frame(
    exc: BaseException | None,
    root_dir: str | None = None,
) -> tuple[str, str, int, str | None]:
    """
    Retourne (relative_file, function_name, lineno, inferred_module_slug)
    en privilégiant la frame la plus proche de l'origine dans modules/, base/ ou core/.
    """
    if exc is None or exc.__traceback__ is None:
        return ("unknown", "unknown", 0, None)

    frames = traceback.extract_tb(exc.__traceback__)
    if not frames:
        return ("unknown", "unknown", 0, None)

    best_module_frame = None
    best_app_frame = None

    # On parcourt depuis l'origine de l'exception (la fin du traceback) vers l'appelant
    for frame in reversed(frames):
        rel = normalize_path(frame.filename, root_dir=root_dir)
        m = _MODULE_PATH_RE.search(rel)
        if m:
            best_module_frame = (rel, frame.name or "unknown", int(frame.lineno or 0), m.group(1))
            break
        if best_app_frame is None:
            if _BASE_PATH_RE.search(rel):
                best_app_frame = (rel, frame.name or "unknown", int(frame.lineno or 0), "base")
            elif _CORE_PATH_RE.search(rel):
                best_app_frame = (rel, frame.name or "unknown", int(frame.lineno or 0), "core")

    if best_module_frame:
        return best_module_frame
    if best_app_frame:
        return best_app_frame

    last = frames[-1]
    return (normalize_path(last.filename, root_dir=root_dir), last.name or "unknown", int(last.lineno or 0), None)


def resolve_module_attribution(
    app: Any,
    *,
    exc: BaseException | None = None,
    explicit_module: str | None = None,
    request: Any = None,
    root_dir: str | None = None,
) -> tuple[str, str, str, str, str]:
    """
    Résout (module_slug, module_version, core_version, origin_file, origin_func).
    """
    origin_file, origin_func, _lineno, tb_module = extract_origin_frame(exc, root_dir=root_dir)

    req_module = None
    if request is not None:
        rm = getattr(request, "module", None)
        if isinstance(rm, str):
            req_module = rm
        elif rm is not None:
            req_module = getattr(rm, "name", None)

    module_slug = (explicit_module or tb_module or req_module or "core").strip() or "core"

    core_version = _get_core_version(app)
    module_version = _get_module_version(app, module_slug, fallback=core_version)
    return module_slug, module_version, core_version, origin_file, origin_func


def _get_core_version(app: Any) -> str:
    if app is None:
        return "0.0.0"
    cfg = getattr(app, "config", None)
    mm = getattr(app, "module_manager", None)
    if mm is not None and hasattr(mm, "get_module_infos"):
        try:
            base_infos = mm.get_module_infos("base") or {}
            if base_infos.get("version"):
                return str(base_infos["version"])
        except Exception:
            pass
    return str(getattr(cfg, "APP_VERSION", None) or getattr(cfg, "VERSION", None) or "2.0.0")


def _get_module_version(app: Any, module_slug: str, fallback: str = "0.0.0") -> str:
    if app is None or module_slug == "core":
        return fallback
    mm = getattr(app, "module_manager", None)
    if mm is not None and hasattr(mm, "get_module_infos"):
        try:
            infos = mm.get_module_infos(module_slug) or {}
            if infos.get("version"):
                return str(infos["version"])
        except Exception:
            pass
    return fallback


def compute_fingerprint(
    *,
    module_slug: str,
    source: str,
    exception_type: str,
    error_code: str,
    origin_file: str,
    origin_func: str,
) -> str:
    """
    Calcule une empreinte de déduplication stable (sans numéro de ligne)
    afin de regrouper toutes les occurrences d'un même bug.
    """
    raw = "|".join([
        (module_slug or "core").strip().lower(),
        (source or "internal").strip().lower(),
        (exception_type or "Exception").strip(),
        (error_code or "unknown").strip().lower(),
        (origin_file or "unknown").strip(),
        (origin_func or "unknown").strip(),
    ])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
