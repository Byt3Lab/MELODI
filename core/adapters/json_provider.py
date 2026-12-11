from __future__ import annotations

import decimal
import json
import os
import uuid
from datetime import date, datetime, time
from typing import Any

from quart.json.provider import DefaultJSONProvider

try:
    import orjson as _orjson
except ImportError:
    _orjson = None


def is_orjson_enabled() -> bool:
    if _orjson is None:
        return False
    raw = str(os.environ.get("MELODI_DISABLE_ORJSON", "")).strip().lower()
    return raw not in ("1", "true", "yes", "on")


def _orjson_default(obj: Any) -> Any:
    if isinstance(obj, decimal.Decimal):
        return float(obj)
    if isinstance(obj, (set, frozenset)):
        return list(obj)
    if isinstance(obj, bytes):
        return obj.decode("utf-8", errors="replace")
    if isinstance(obj, (datetime, date, time)):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if hasattr(obj, "to_dict") and callable(obj.to_dict):
        return obj.to_dict()
    raise TypeError(f"Type is not JSON serializable: {type(obj).__name__}")


def fast_json_dumps_bytes(obj: Any, *, sort_keys: bool = False) -> bytes:
    if is_orjson_enabled():
        options = _orjson.OPT_NON_STR_KEYS | _orjson.OPT_NAIVE_UTC
        if sort_keys:
            options |= _orjson.OPT_SORT_KEYS
        return _orjson.dumps(obj, default=_orjson_default, option=options)
    return json.dumps(obj, ensure_ascii=False, sort_keys=sort_keys, default=_orjson_default).encode("utf-8")


def fast_json_dumps(obj: Any, *, sort_keys: bool = False) -> str:
    return fast_json_dumps_bytes(obj, sort_keys=sort_keys).decode("utf-8")


def fast_json_loads(data: str | bytes | bytearray) -> Any:
    if is_orjson_enabled():
        return _orjson.loads(data)
    if isinstance(data, (bytes, bytearray)):
        data = data.decode("utf-8")
    return json.loads(data)


class OrjsonProvider(DefaultJSONProvider):
    """Fournisseur JSON Quart haute performance basé sur orjson (Rust)."""

    def dumps(self, object_: Any, **kwargs: Any) -> str:
        sort_keys = bool(kwargs.get("sort_keys", self.sort_keys))
        return fast_json_dumps(object_, sort_keys=sort_keys)

    def loads(self, object_: str | bytes, **kwargs: Any) -> Any:
        return fast_json_loads(object_)

    def response(self, *args: Any, **kwargs: Any):
        obj = self._prepare_response_obj(args, kwargs)
        payload = fast_json_dumps_bytes(obj, sort_keys=bool(self.sort_keys))
        return self._app.response_class(payload, mimetype=self.mimetype)


def install_json_provider(quart_app: Any) -> str:
    """Active OrjsonProvider sur l'instance Quart si orjson est disponible et non désactivé.
    Retourne 'orjson' ou 'stdlib'."""
    if is_orjson_enabled():
        quart_app.json = OrjsonProvider(quart_app)
        return "orjson"
    return "stdlib"
