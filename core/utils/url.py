from __future__ import annotations

import os
import json
import hashlib
import pathlib
from functools import lru_cache
from typing import Callable, Any
from urllib.parse import quote

_PROJECT_ROOT = pathlib.Path(__file__).resolve().parents[2]
_PATH_DIR_BASE_MODULE = os.path.join(str(_PROJECT_ROOT), "base")
_PATH_DIR_MODULES = os.path.join(str(_PROJECT_ROOT), "modules")

try:
    from core import PATH_DIR_BASE_MODULE, PATH_DIR_MODULES
except ImportError:
    PATH_DIR_BASE_MODULE = _PATH_DIR_BASE_MODULE
    PATH_DIR_MODULES = _PATH_DIR_MODULES

ScopeHandler = Callable[[dict[str, Any]], str]


def _validate_and_normalize_path(raw_path: Any) -> str:
    """
    Validates and normalizes static path segments.
    Prevents directory traversal (e.g. '..').
    """
    if raw_path is None:
        raise ValueError("Missing required option 'path'")

    if isinstance(raw_path, (list, tuple)):
        if len(raw_path) == 0:
            raise ValueError("Path cannot be empty")
        segments: list[str] = []
        for item in raw_path:
            if item is None:
                continue
            item_str = str(item).strip()
            parts = [p.strip() for p in item_str.replace("\\", "/").split("/") if p.strip()]
            for p in parts:
                if p == "..":
                    raise ValueError("Path traversal prohibited")
                if p != ".":
                    segments.append(p)
        if not segments:
            raise ValueError("Path cannot be empty")
        return "/".join(segments)
    elif isinstance(raw_path, str):
        raw_str = raw_path.strip()
        if not raw_str:
            raise ValueError("Path cannot be empty")
        parts = [p.strip() for p in raw_str.replace("\\", "/").split("/") if p.strip()]
        for p in parts:
            if p == "..":
                raise ValueError("Path traversal prohibited")
        segments = [p for p in parts if p != "."]
        if not segments:
            raise ValueError("Path cannot be empty")
        return "/".join(segments)
    else:
        raise TypeError("The 'path' option must be a string or a list of path segments")


@lru_cache(maxsize=128)
def _get_module_version(module: str) -> str:
    """Reads module version from infos.json, falling back to '1.0.0'."""
    try:
        if module == "base":
            infos_path = os.path.join(PATH_DIR_BASE_MODULE, "infos.json")
        else:
            infos_path = os.path.join(PATH_DIR_MODULES, module, "infos.json")
        if os.path.exists(infos_path):
            with open(infos_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            ver = data.get("version")
            if ver:
                return str(ver).strip()
    except Exception:
        pass
    return "1.0.0"


@lru_cache(maxsize=2048)
def _get_file_content_hash(file_path: str, mtime: float) -> str:
    """Computes an 8-char SHA-256 hash cached by file path and modification time."""
    try:
        with open(file_path, "rb") as f:
            content = f.read()
        return hashlib.sha256(content).hexdigest()[:8]
    except Exception:
        return str(int(mtime))


def resolve_asset_version(module: str, clean_path: str) -> str:
    """
    Resolves the asset version token.
    If the file exists on disk, computes a content hash cached with @lru_cache.
    Otherwise falls back to the module version from infos.json or '1.0.0'.
    """
    if module == "base":
        abs_path = os.path.join(PATH_DIR_BASE_MODULE, "static", clean_path)
    else:
        abs_path = os.path.join(PATH_DIR_MODULES, module, "static", clean_path)

    if os.path.exists(abs_path) and os.path.isfile(abs_path):
        try:
            mtime = os.path.getmtime(abs_path)
            return _get_file_content_hash(abs_path, mtime)
        except OSError:
            pass

    return _get_module_version(module)


def resolve_static_url(options: dict[str, Any]) -> str:
    """
    Resolves static asset URLs.

    Required options:
        module (str): Name of the module (e.g. 'base', 'crm').
        path (list[str] | str): Path segments or relative path.
    Optional options:
        v / version (str): Cache-busting version override.
    """
    if "module" not in options or options["module"] is None:
        raise ValueError("Missing required option 'module'")
    module = options["module"]
    if not isinstance(module, str):
        raise TypeError("The 'module' option must be a string")
    module_clean = module.strip()
    if not module_clean:
        raise ValueError("Module name cannot be empty")
    if not module_clean or any(c in module_clean for c in (" ", "\t", "\n", "\r", "?", "&", "#", "=", "/", "\\", "..")):
        raise ValueError("Invalid module name")

    if "path" not in options or options["path"] is None:
        raise ValueError("Missing required option 'path'")
    raw_path = options["path"]
    clean_path = _validate_and_normalize_path(raw_path)

    v_override = options.get("v")
    if v_override is None:
        v_override = options.get("version")

    if v_override is not None:
        version_token = quote(str(v_override).strip(), safe="")
    else:
        version_token = quote(str(resolve_asset_version(module_clean, clean_path)).strip(), safe="")

    quoted_path = quote(clean_path, safe="/")
    return f"/static/{module_clean}/{quoted_path}?v={version_token}"


def resolve_icons_url(options: dict[str, Any]) -> str:
    """
    Resolves system icon URLs.

    Required options:
        name (str): Icon name without '.svg' (e.g. 'search', 'inventory_2').
    Optional options:
        color / fill (str): SVG fill color or hex code (e.g. 'red', '#10b981').
        size (int | str): Dimensions (e.g. 24, '18px').
        raw (bool): If True, returns direct static path to uncolored SVG.
        v / version (str): Cache-busting override when raw=True.
    """
    if "name" not in options or options["name"] is None:
        raise ValueError("Missing required option 'name'")
    name = options["name"]
    if not isinstance(name, str):
        raise TypeError("The 'name' option must be a string")
    name_clean = name.strip()
    if name_clean.lower().endswith(".svg"):
        name_clean = name_clean[:-4].strip()
    parts = [p.strip() for p in name_clean.replace("\\", "/").split("/") if p.strip()]
    safe_parts = [p for p in parts if p not in ("..", ".")]
    name_clean = "/".join(safe_parts)
    if not name_clean:
        raise ValueError("Icon name cannot be empty")

    if options.get("raw") is True:
        v = options.get("v") or options.get("version")
        if v:
            return f"/static/base/icons/{name_clean}.svg?v={quote(str(v).strip(), safe='')}"
        return f"/static/base/icons/{name_clean}.svg"

    fill = options.get("fill")
    if fill is None:
        fill = options.get("color")

    fill_str: str | None = None
    if fill is not None:
        fill_raw = str(fill).strip()
        if fill_raw:
            if fill_raw.startswith("#"):
                fill_str = "%23" + quote(fill_raw[1:], safe="")
            elif fill_raw.startswith("%23"):
                fill_str = "%23" + quote(fill_raw[3:], safe="")
            else:
                fill_str = quote(fill_raw, safe="")

    size = options.get("size")
    size_str: str | None = None
    if size is not None:
        s = str(size).strip()
        if s.lower().endswith("px"):
            s = s[:-2].strip()
        if s:
            size_str = quote(s, safe="")

    params: list[str] = [f"name={quote(name_clean, safe='/')}"]
    if fill_str is not None:
        params.append(f"fill={fill_str}")
    if size_str is not None:
        params.append(f"size={size_str}")

    return f"/static_base_icons?{'&'.join(params)}"


class UrlRegistry:
    """
    Extensible scope registry for formatting URLs across MELODI.
    """

    def __init__(self, register_defaults: bool = True) -> None:
        self._scopes: dict[str, ScopeHandler] = {}
        if register_defaults:
            self.register_scope("static", resolve_static_url)
            self.register_scope("icons", resolve_icons_url)

    def register_scope(
        self,
        scope: str,
        handler: ScopeHandler,
        overwrite: bool = False,
        **kwargs: Any,
    ) -> None:
        """
        Registers a new scope handler.

        Args:
            scope: Non-empty string identifying the scope.
            handler: Callable taking options dict and returning URL string.
            overwrite: If False, raises ValueError if scope already exists.
        """
        allow_overwrite = kwargs.get("override", overwrite)
        if not isinstance(scope, str):
            raise TypeError("Scope must be a string")
        clean_scope = scope.strip()
        if not clean_scope:
            raise ValueError("Scope cannot be empty")
        if not callable(handler):
            raise TypeError("Scope handler must be callable")
        if clean_scope in self._scopes and not allow_overwrite:
            raise ValueError(f"Scope '{clean_scope}' is already registered")
        self._scopes[clean_scope] = handler

    def has_scope(self, scope: str) -> bool:
        """Checks if a scope is registered."""
        if not isinstance(scope, str):
            return False
        return scope.strip() in self._scopes

    def list_scopes(self) -> list[str]:
        """Returns a list of all registered scope names."""
        return list(self._scopes.keys())

    def unregister_scope(self, scope: str) -> bool:
        """Removes a registered scope, returning True if it existed."""
        if not isinstance(scope, str):
            return False
        return self._scopes.pop(scope.strip(), None) is not None

    def format_url(self, scope: str, options: dict[str, Any]) -> str:
        """
        Formats a URL using the registered handler for the given scope.

        Args:
            scope: The scope identifier.
            options: Dictionary of options.

        Returns:
            Formatted URL string.
        """
        if not isinstance(scope, str):
            raise TypeError("Scope must be a string")
        clean_scope = scope.strip()
        if not clean_scope:
            raise ValueError("Scope cannot be empty")
        if not isinstance(options, dict):
            raise TypeError("Options must be a dictionary")
        if clean_scope not in self._scopes:
            raise ValueError(f"Unknown scope: '{clean_scope}'")
        return self._scopes[clean_scope](options)

    def resolve(self, scope: str, options: dict[str, Any]) -> str:
        """Alias for format_url for compatibility."""
        return self.format_url(scope, options)


# Default global singleton registry
url_registry = UrlRegistry()


def _url(scope: str, options: dict[str, Any]) -> str:
    """
    Universal URL helper function.

    Args:
        scope: Scope identifier (e.g. 'static', 'icons').
        options: Dictionary of options.

    Returns:
        Formatted URL string.
    """
    return url_registry.format_url(scope, options)


def register_scope(
    scope: str,
    handler: ScopeHandler,
    overwrite: bool = False,
    **kwargs: Any,
) -> None:
    """
    Registers a scope handler in the default global registry.
    """
    url_registry.register_scope(scope, handler, overwrite=overwrite, **kwargs)
