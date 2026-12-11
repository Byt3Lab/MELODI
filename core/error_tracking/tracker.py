from __future__ import annotations

import logging
import time
import traceback
from typing import Any, Awaitable, Callable

from .attribution import compute_fingerprint, generate_error_id, resolve_module_attribution
from .exceptions import MelodiError
from .models import ErrorEvent, ErrorSeverity, ErrorSource
from .scrubber import normalize_path, scrub_mapping, scrub_stacktrace, scrub_text

logger = logging.getLogger("core.error_tracking")

LocalSinkCallable = Callable[[ErrorEvent], Awaitable[Any]]


class ErrorTracker:
    """
    Service centralisé de suivi des bugs et erreurs (exposé sur `app.error_tracker`).

    Fonctionnement :
    - Capture automatique (Dispatcher HTTP/API) et explicite (`capture_exception`,
      `capture_message`, `capture_client_error`).
    - Nettoyage automatique PII/secrets (`scrubber.py`).
    - Attribution automatique au module fautif + fingerprint de déduplication.
    - Persistance locale déléguée à un `local_sink` asynchrone (enregistré par `base`).
    - Extensibilité 100 % native via `HookManager` (namespace `"core"`) :
      * Actions exposées : `error_tracker.capture_exception`, `error_tracker.capture_message`,
        `error_tracker.capture_client_error`
      * Filters exposés : `error_tracker.collect_context`, `error_tracker.before_capture`
      * Events notifiés : `error_tracker.captured`, `error_tracker.captured.<module_slug>`
    """

    MAX_EVENTS_PER_SECOND = 25
    HOOK_NAMESPACE = "core"

    ACTION_CAPTURE_EXCEPTION = "error_tracker.capture_exception"
    ACTION_CAPTURE_MESSAGE = "error_tracker.capture_message"
    ACTION_CAPTURE_CLIENT_ERROR = "error_tracker.capture_client_error"

    FILTER_COLLECT_CONTEXT = "error_tracker.collect_context"
    FILTER_BEFORE_CAPTURE = "error_tracker.before_capture"

    EVENT_CAPTURED = "error_tracker.captured"

    def __init__(self, app: Any = None):
        self.app = app
        self._local_sink: LocalSinkCallable | None = None
        self._enabled: bool = True
        self._window_second: int = 0
        self._window_count: int = 0
        self._register_core_actions()

    def _register_core_actions(self) -> None:
        """Enregistre les actions universelles de tracking dans HookManager (namespace 'core')."""
        hm = getattr(self.app, "hook_manager", None)
        action_mgr = getattr(hm, "action", None)
        if action_mgr is None:
            return

        async def _action_capture_exception(payload: dict[str, Any]) -> dict[str, Any]:
            data = payload if isinstance(payload, dict) else {}
            exc = data.get("exception") or data.get("exc")
            if not isinstance(exc, BaseException):
                msg = str(data.get("message") or "Exception non fournie")
                exc = RuntimeError(msg)
            err_id = await self.capture_exception(
                exc,
                module=data.get("module"),
                source=str(data.get("source") or ErrorSource.INTERNAL.value),
                severity=data.get("severity"),
                error_code=data.get("error_code"),
                request=data.get("request"),
                context=data.get("context") if isinstance(data.get("context"), dict) else None,
                tags=data.get("tags") if isinstance(data.get("tags"), dict) else None,
            )
            return {"error_id": err_id, "captured": err_id is not None}

        async def _action_capture_message(payload: dict[str, Any]) -> dict[str, Any]:
            data = payload if isinstance(payload, dict) else {}
            err_id = await self.capture_message(
                str(data.get("message") or ""),
                module=str(data.get("module") or "core"),
                source=str(data.get("source") or ErrorSource.INTERNAL.value),
                severity=str(data.get("severity") or ErrorSeverity.ERROR.value),
                error_code=data.get("error_code"),
                context=data.get("context") if isinstance(data.get("context"), dict) else None,
                tags=data.get("tags") if isinstance(data.get("tags"), dict) else None,
                origin_file=str(data.get("origin_file") or "message"),
                origin_func=str(data.get("origin_func") or "capture_message"),
            )
            return {"error_id": err_id, "captured": err_id is not None}

        async def _action_capture_client_error(payload: dict[str, Any]) -> dict[str, Any]:
            data = payload if isinstance(payload, dict) else {}
            err_id = await self.capture_client_error(
                message=str(data.get("message") or ""),
                module=str(data.get("module") or "base"),
                error_type=str(data.get("error_type") or "ClientError"),
                stacktrace=str(data.get("stacktrace") or ""),
                url=str(data.get("url") or ""),
                context=data.get("context") if isinstance(data.get("context"), dict) else None,
            )
            return {"error_id": err_id, "captured": err_id is not None}

        for name, fn in (
            (self.ACTION_CAPTURE_EXCEPTION, _action_capture_exception),
            (self.ACTION_CAPTURE_MESSAGE, _action_capture_message),
            (self.ACTION_CAPTURE_CLIENT_ERROR, _action_capture_client_error),
        ):
            try:
                action_mgr.remove(self.HOOK_NAMESPACE, name)
                action_mgr.register(self.HOOK_NAMESPACE, name, fn)
            except Exception as err:
                logger.debug("[ErrorTracker] Unable to register action '%s': %s", name, err)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = bool(enabled)

    def is_enabled(self) -> bool:
        return self._enabled

    def set_local_sink(self, sink: LocalSinkCallable | None) -> None:
        self._local_sink = sink

    def _get_root_dir(self) -> str | None:
        cfg = getattr(self.app, "config", None)
        return getattr(cfg, "PATH_DIR_RACINE", None)

    def _check_rate_limit(self) -> bool:
        now_sec = int(time.monotonic())
        if now_sec != self._window_second:
            self._window_second = now_sec
            self._window_count = 0
        self._window_count += 1
        return self._window_count <= self.MAX_EVENTS_PER_SECOND

    def _extract_request_context(self, request: Any) -> dict[str, Any]:
        if request is None:
            return {}
        ctx: dict[str, Any] = {}
        try:
            method = getattr(request, "method", None)
            path = getattr(request, "path", None)
            if method:
                ctx["method"] = str(method)
            if path:
                ctx["route"] = str(path)
            headers = getattr(request, "headers", None)
            if headers and hasattr(headers, "get"):
                ua = headers.get("User-Agent") or headers.get("user-agent")
                if ua:
                    ctx["user_agent"] = str(ua)[:200]
        except Exception:
            pass
        return ctx

    async def _run_filter(self, filter_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        hm = getattr(self.app, "hook_manager", None)
        filter_mgr = getattr(hm, "filter", None)
        if filter_mgr is None:
            return payload
        try:
            res = await filter_mgr.execute(self.HOOK_NAMESPACE, filter_name, payload)
            return res if isinstance(res, dict) else payload
        except Exception as err:
            logger.debug("[ErrorTracker] filter '%s' failed: %s", filter_name, err)
            return payload

    async def _notify_captured(self, event: ErrorEvent) -> None:
        hm = getattr(self.app, "hook_manager", None)
        event_mgr = getattr(hm, "event_listener", None)
        if event_mgr is None:
            return
        payload = event.to_payload()
        try:
            await event_mgr.notify(self.HOOK_NAMESPACE, self.EVENT_CAPTURED, payload)
            if event.module_slug:
                await event_mgr.notify(
                    self.HOOK_NAMESPACE,
                    f"{self.EVENT_CAPTURED}.{event.module_slug}",
                    payload,
                )
        except Exception as err:
            logger.debug("[ErrorTracker] event notification failed: %s", err)

    async def _dispatch_event(self, event: ErrorEvent) -> str | None:
        root_dir = self._get_root_dir()
        before_payload = await self._run_filter(
            self.FILTER_BEFORE_CAPTURE,
            {
                "skip": False,
                "module_slug": event.module_slug,
                "severity": event.severity,
                "error_code": event.error_code,
                "tags": dict(event.tags),
                "context": dict(event.context),
                "event": event.to_payload(),
            },
        )
        if before_payload.get("skip") is True:
            return None

        if isinstance(before_payload.get("severity"), str) and before_payload["severity"].strip():
            event.severity = before_payload["severity"].strip()
        if isinstance(before_payload.get("error_code"), str) and before_payload["error_code"].strip():
            event.error_code = before_payload["error_code"].strip()
        if isinstance(before_payload.get("tags"), dict):
            event.tags = {
                str(k)[:50]: scrub_text(str(v), root_dir=root_dir, max_length=120)
                for k, v in before_payload["tags"].items()
            }
        if isinstance(before_payload.get("context"), dict):
            event.context = scrub_mapping(before_payload["context"], root_dir=root_dir)

        if self._local_sink is not None:
            try:
                await self._local_sink(event)
            except Exception as sink_err:
                logger.debug("[ErrorTracker] local_sink failed: %s", sink_err)

        await self._notify_captured(event)
        return event.error_id

    async def capture_exception(
        self,
        exc: BaseException,
        *,
        module: str | None = None,
        source: str = ErrorSource.INTERNAL.value,
        severity: str | None = None,
        error_code: str | None = None,
        request: Any = None,
        context: dict[str, Any] | None = None,
        tags: dict[str, str] | None = None,
    ) -> str | None:
        """
        Capture une exception, la nettoie, calcule son fingerprint, exécute les
        filters/events du Core et la persiste localement. Retourne le `error_id`
        (ou None si non reportable, désactivé ou filtré par `before_capture`).
        """
        if not self._enabled:
            return None

        if isinstance(exc, MelodiError) and not exc.reportable:
            return None

        if not self._check_rate_limit():
            return None

        root_dir = self._get_root_dir()
        explicit_module = module or (exc.module if isinstance(exc, MelodiError) else None)
        module_slug, module_version, core_version, origin_file, origin_func = resolve_module_attribution(
            self.app,
            exc=exc,
            explicit_module=explicit_module,
            request=request,
            root_dir=root_dir,
        )

        resolved_code = error_code or (exc.code if isinstance(exc, MelodiError) else f"{module_slug}.unhandled_exception")
        resolved_severity = severity or (exc.severity if isinstance(exc, MelodiError) else ErrorSeverity.ERROR.value)
        exc_type = type(exc).__name__

        raw_tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        cleaned_tb = scrub_stacktrace(raw_tb, root_dir=root_dir)
        cleaned_msg = scrub_text(str(exc) or exc_type, root_dir=root_dir)

        merged_ctx: dict[str, Any] = {}
        merged_ctx.update(self._extract_request_context(request))
        if isinstance(exc, MelodiError) and exc.context:
            merged_ctx.update(exc.context)
        if isinstance(context, dict):
            merged_ctx.update(context)

        hook_res = await self._run_filter(
            self.FILTER_COLLECT_CONTEXT,
            {
                "module_slug": module_slug,
                "context": {},
                "event": {"error_code": resolved_code, "exception_type": exc_type, "source": source},
            },
        )
        if isinstance(hook_res.get("context"), dict) and hook_res["context"]:
            merged_ctx["module_diagnostic"] = hook_res["context"]

        cleaned_ctx = scrub_mapping(merged_ctx, root_dir=root_dir)
        cleaned_tags = {str(k)[:50]: scrub_text(str(v), root_dir=root_dir, max_length=120) for k, v in (tags or {}).items()}

        fingerprint = compute_fingerprint(
            module_slug=module_slug,
            source=source,
            exception_type=exc_type,
            error_code=resolved_code,
            origin_file=origin_file,
            origin_func=origin_func,
        )
        error_id = generate_error_id()

        event = ErrorEvent(
            error_id=error_id,
            fingerprint=fingerprint,
            source=source,
            severity=resolved_severity,
            module_slug=module_slug,
            module_version=module_version,
            core_version=core_version,
            error_code=resolved_code,
            exception_type=exc_type,
            message=cleaned_msg,
            stacktrace=cleaned_tb,
            context=cleaned_ctx,
            tags=cleaned_tags,
        )
        return await self._dispatch_event(event)

    async def capture_message(
        self,
        message: str,
        *,
        module: str = "core",
        source: str = ErrorSource.INTERNAL.value,
        severity: str = ErrorSeverity.ERROR.value,
        error_code: str | None = None,
        context: dict[str, Any] | None = None,
        tags: dict[str, str] | None = None,
        origin_file: str = "message",
        origin_func: str = "capture_message",
    ) -> str | None:
        if not self._enabled or not self._check_rate_limit():
            return None

        root_dir = self._get_root_dir()
        module_slug, module_version, core_version, _, _ = resolve_module_attribution(
            self.app,
            exc=None,
            explicit_module=module,
            root_dir=root_dir,
        )
        resolved_code = error_code or f"{module_slug}.message"
        cleaned_msg = scrub_text(message, root_dir=root_dir)
        cleaned_ctx = scrub_mapping(context or {}, root_dir=root_dir)
        cleaned_tags = {str(k)[:50]: scrub_text(str(v), root_dir=root_dir, max_length=120) for k, v in (tags or {}).items()}

        fingerprint = compute_fingerprint(
            module_slug=module_slug,
            source=source,
            exception_type="Message",
            error_code=resolved_code,
            origin_file=normalize_path(origin_file, root_dir=root_dir),
            origin_func=origin_func,
        )
        error_id = generate_error_id()

        event = ErrorEvent(
            error_id=error_id,
            fingerprint=fingerprint,
            source=source,
            severity=severity,
            module_slug=module_slug,
            module_version=module_version,
            core_version=core_version,
            error_code=resolved_code,
            exception_type="Message",
            message=cleaned_msg,
            stacktrace="",
            context=cleaned_ctx,
            tags=cleaned_tags,
        )
        return await self._dispatch_event(event)

    async def capture_client_error(
        self,
        *,
        message: str,
        module: str = "base",
        error_type: str = "ClientError",
        stacktrace: str = "",
        url: str = "",
        context: dict[str, Any] | None = None,
    ) -> str | None:
        """Capture une erreur remontée depuis le frontend (MelodiJS / navigateur)."""
        if not self._enabled or not self._check_rate_limit():
            return None

        root_dir = self._get_root_dir()
        module_slug, module_version, core_version, _, _ = resolve_module_attribution(
            self.app,
            exc=None,
            explicit_module=module or "base",
            root_dir=root_dir,
        )
        cleaned_msg = scrub_text(message, root_dir=root_dir)
        cleaned_tb = scrub_stacktrace(stacktrace, root_dir=root_dir)
        merged_ctx = dict(context or {})
        if url:
            merged_ctx["url"] = str(url)[:500]
        cleaned_ctx = scrub_mapping(merged_ctx, root_dir=root_dir)

        resolved_code = f"{module_slug}.frontend.{error_type.lower()}"
        fingerprint = compute_fingerprint(
            module_slug=module_slug,
            source=ErrorSource.FRONTEND.value,
            exception_type=error_type,
            error_code=resolved_code,
            origin_file=(url.split("?")[0][:120] if url else "frontend"),
            origin_func=error_type,
        )
        error_id = generate_error_id()

        event = ErrorEvent(
            error_id=error_id,
            fingerprint=fingerprint,
            source=ErrorSource.FRONTEND.value,
            severity=ErrorSeverity.ERROR.value,
            module_slug=module_slug,
            module_version=module_version,
            core_version=core_version,
            error_code=resolved_code,
            exception_type=error_type,
            message=cleaned_msg,
            stacktrace=cleaned_tb,
            context=cleaned_ctx,
            tags={"channel": "frontend"},
        )
        return await self._dispatch_event(event)
