from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple, TYPE_CHECKING

from core.utils.url import _url

if TYPE_CHECKING:
    from core import Application

logger = logging.getLogger("base.spotlight_registry")

VALID_MODES = ("", ">", "/")
VALID_ACTION_TYPES = ("navigate", "api_post", "js_event", "subpage")
QUERY_CACHE_TTL_SECONDS = 15.0
MAX_LOCAL_CACHE_ENTRIES = 256
MAX_CONCURRENT_MODULE_PROVIDERS = 3


def resolve_spotlight_icon(icon: Optional[str], default_name: str = "bolt") -> str:
    """Résout un nom d'icône MELODI ou une URL en URL versionnée via _url."""
    if not icon:
        return _url("icons", {"name": default_name})
    cleaned = icon.strip()
    if cleaned.startswith("http://") or cleaned.startswith("https://") or cleaned.startswith("/"):
        return cleaned
    return _url("icons", {"name": cleaned})


def _check_perm(user: Optional[dict], permission: Optional[str], app: Optional[Application]) -> bool:
    """Vérifie la permission RBAC de façon sûre via core.utils.check_user_permission."""
    if not permission:
        return True
    if not user:
        return False
    if user.get("is_sudo"):
        return True
    try:
        from core.utils import check_user_permission
        return bool(check_user_permission(user, permission, app))
    except Exception:
        return False


def _translate(
    app: Optional[Application],
    module_name: str,
    key: Optional[str],
    default: str,
    lang: Optional[str] = None,
) -> str:
    """Résout une clé de traduction via le module propriétaire ou le traducteur global."""
    if not key:
        return default
    try:
        modules = getattr(getattr(app, "module_manager", None), "modules", None) or {}
        mod = modules.get(module_name)
        if mod is not None and hasattr(mod, "t"):
            translated = mod.t(key, default=default, lang=lang)
            if translated:
                return str(translated)
    except Exception:
        pass
    try:
        from core.utils.translation import t as global_t
        translated = global_t(key, default=default, lang=lang)
        if translated:
            return str(translated)
    except Exception:
        pass
    return default


@dataclass
class SpotlightCommand:
    id: str
    title: str
    module: str = "base"
    subtitle: str = ""
    icon: str = "bolt"
    mode: str = ">"
    category: str = ""
    keywords: List[str] = field(default_factory=list)
    action_type: str = "navigate"  # navigate | api_post | js_event | subpage
    url: Optional[str] = None
    confirm_message: Optional[str] = None
    event_name: Optional[str] = None
    event_detail: Dict[str, Any] = field(default_factory=dict)
    children: List["SpotlightCommand"] = field(default_factory=list)
    required_permission: Optional[str] = None
    shortcut: Optional[str] = None
    priority: int = 50
    title_key: Optional[str] = None
    subtitle_key: Optional[str] = None
    category_key: Optional[str] = None
    confirm_message_key: Optional[str] = None

    @classmethod
    def from_dict(cls, data: Dict[str, Any], default_module: str = "base") -> "SpotlightCommand":
        raw_mode = str(data.get("mode", ">") or "").strip()
        mode = raw_mode if raw_mode in VALID_MODES else ">"

        raw_action = str(data.get("action_type", "navigate") or "navigate").strip()
        action_type = raw_action if raw_action in VALID_ACTION_TYPES else "navigate"

        raw_children = data.get("children") or []
        children: List[SpotlightCommand] = []
        for ch in raw_children:
            if isinstance(ch, SpotlightCommand):
                children.append(ch)
            elif isinstance(ch, dict) and ch.get("id") and ch.get("title"):
                children.append(cls.from_dict(ch, default_module=data.get("module") or default_module))

        raw_kw = data.get("keywords") or []
        keywords = [str(k) for k in raw_kw] if isinstance(raw_kw, (list, tuple)) else [str(raw_kw)]

        return cls(
            id=str(data["id"]).strip(),
            title=str(data["title"]).strip(),
            module=str(data.get("module") or default_module).strip(),
            subtitle=str(data.get("subtitle") or "").strip(),
            icon=str(data.get("icon") or "bolt").strip(),
            mode=mode,
            category=str(data.get("category") or "").strip(),
            keywords=keywords,
            action_type=action_type,
            url=str(data["url"]).strip() if data.get("url") else None,
            confirm_message=str(data["confirm_message"]).strip() if data.get("confirm_message") else None,
            event_name=str(data["event_name"]).strip() if data.get("event_name") else None,
            event_detail=dict(data.get("event_detail") or {}),
            children=children,
            required_permission=str(data["required_permission"]).strip() if data.get("required_permission") else None,
            shortcut=str(data["shortcut"]).strip() if data.get("shortcut") else None,
            priority=int(data.get("priority", 50)),
            title_key=str(data["title_key"]).strip() if data.get("title_key") else None,
            subtitle_key=str(data["subtitle_key"]).strip() if data.get("subtitle_key") else None,
            category_key=str(data["category_key"]).strip() if data.get("category_key") else None,
            confirm_message_key=str(data["confirm_message_key"]).strip() if data.get("confirm_message_key") else None,
        )

    def to_dict(
        self,
        user: Optional[dict] = None,
        app: Optional[Application] = None,
        lang: Optional[str] = None,
    ) -> Dict[str, Any]:
        visible_children = [
            ch.to_dict(user=user, app=app, lang=lang)
            for ch in sorted(self.children, key=lambda c: (-c.priority, c.title.lower()))
            if _check_perm(user, ch.required_permission, app)
        ]
        confirm_msg = (
            _translate(app, self.module, self.confirm_message_key, self.confirm_message or "", lang)
            if (self.confirm_message or self.confirm_message_key)
            else None
        )
        return {
            "id": self.id,
            "module": self.module,
            "title": _translate(app, self.module, self.title_key, self.title, lang),
            "subtitle": _translate(app, self.module, self.subtitle_key, self.subtitle, lang),
            "icon": resolve_spotlight_icon(self.icon),
            "mode": self.mode,
            "category": _translate(app, self.module, self.category_key, self.category, lang),
            "keywords": self.keywords,
            "action_type": self.action_type,
            "url": self.url,
            "confirm_message": confirm_msg,
            "event_name": self.event_name,
            "event_detail": self.event_detail,
            "children": visible_children,
            "shortcut": self.shortcut,
            "priority": self.priority,
        }


SpotlightProviderHandler = Callable[[str, Dict[str, Any], Dict[str, Any]], Awaitable[List[Dict[str, Any]]]]


@dataclass
class SpotlightProvider:
    """
    Cible de recherche rapide déclarée par un module :
    accessible via `query:<module>` ou `query:<module>.<filter_name> <terme>`.
    """

    id: str
    module: str
    label: str
    handler: SpotlightProviderHandler
    filter_name: Optional[str] = None
    description: str = ""
    icon: str = "search"
    placeholder: str = ""
    required_permission: Optional[str] = None
    see_all_url_template: Optional[str] = None
    see_all_label: Optional[str] = None
    priority: int = 50
    timeout_seconds: float = 1.5
    label_key: Optional[str] = None
    description_key: Optional[str] = None
    placeholder_key: Optional[str] = None
    see_all_label_key: Optional[str] = None

    @property
    def target_key(self) -> str:
        mod = self.module.strip().lower()
        if self.filter_name:
            return f"{mod}.{self.filter_name.strip().lower()}"
        return mod

    def to_meta(self, app: Optional[Application] = None, lang: Optional[str] = None) -> Dict[str, Any]:
        see_all_lbl = (
            _translate(app, self.module, self.see_all_label_key, self.see_all_label or "", lang)
            if (self.see_all_label or self.see_all_label_key)
            else None
        )
        return {
            "id": self.id,
            "target": self.target_key,
            "module": self.module,
            "filter_name": self.filter_name,
            "label": _translate(app, self.module, self.label_key, self.label, lang),
            "description": _translate(app, self.module, self.description_key, self.description, lang),
            "icon": resolve_spotlight_icon(self.icon, default_name="search"),
            "placeholder": _translate(app, self.module, self.placeholder_key, self.placeholder, lang),
            "see_all_url_template": self.see_all_url_template,
            "see_all_label": see_all_lbl,
            "priority": self.priority,
        }


class SpotlightRegistry:
    """
    Registre centralisé et extensible du Spotlight MELODI.
    - Commandes statiques & sous-pages filtrées RBAC.
    - Recherche ciblée `query:<module>[.<filtre>] <terme>` sans fan-out DB inter-modules,
      protégée par RBAC, timeout individuel, sémaphore et cache TTL court (15s).
    """

    _instance: Optional["SpotlightRegistry"] = None

    def __init__(self, app: Optional[Application] = None):
        self.app = app
        self._commands: Dict[str, SpotlightCommand] = {}
        self._providers: Dict[str, SpotlightProvider] = {}
        self._query_cache: Dict[str, Tuple[float, Dict[str, Any]]] = {}

    @classmethod
    def get_instance(cls, app: Optional[Application] = None) -> "SpotlightRegistry":
        if cls._instance is None:
            cls._instance = cls(app)
        elif app is not None and cls._instance.app is None:
            cls._instance.app = app
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """Utilisé principalement par la suite de tests unitaires."""
        cls._instance = None

    def clear_query_cache(self) -> None:
        self._query_cache.clear()

    def register_command(self, command: SpotlightCommand | Dict[str, Any], module_name: str = "base") -> SpotlightCommand:
        cmd = command if isinstance(command, SpotlightCommand) else SpotlightCommand.from_dict(command, default_module=module_name)
        if not cmd.id or not cmd.title:
            raise ValueError("SpotlightCommand requiert 'id' et 'title'")
        self._commands[cmd.id] = cmd
        return cmd

    def register_commands(self, commands: List[SpotlightCommand | Dict[str, Any]], module_name: str = "base") -> int:
        count = 0
        for item in commands:
            try:
                self.register_command(item, module_name=module_name)
                count += 1
            except Exception as exc:
                logger.warning("Commande Spotlight ignorée (%s): %s", module_name, exc)
        return count

    def register_provider(self, provider: SpotlightProvider | Dict[str, Any], module_name: str = "base") -> SpotlightProvider:
        if isinstance(provider, SpotlightProvider):
            prov = provider
        else:
            handler = provider.get("handler")
            if not callable(handler):
                raise ValueError("SpotlightProvider requiert un 'handler' callable async")
            raw_filter = provider.get("filter_name") or provider.get("filter")
            filter_name = str(raw_filter).strip().lower() if raw_filter else None
            prov = SpotlightProvider(
                id=str(provider["id"]).strip(),
                module=str(provider.get("module") or module_name).strip(),
                label=str(provider.get("label") or provider["id"]).strip(),
                handler=handler,
                filter_name=filter_name,
                description=str(provider.get("description") or "").strip(),
                icon=str(provider.get("icon") or "search").strip(),
                placeholder=str(provider.get("placeholder") or "").strip(),
                required_permission=str(provider["required_permission"]).strip() if provider.get("required_permission") else None,
                see_all_url_template=str(provider["see_all_url_template"]).strip() if provider.get("see_all_url_template") else None,
                see_all_label=str(provider["see_all_label"]).strip() if provider.get("see_all_label") else None,
                priority=int(provider.get("priority", 50)),
                timeout_seconds=float(provider.get("timeout_seconds", 1.5)),
                label_key=str(provider["label_key"]).strip() if provider.get("label_key") else None,
                description_key=str(provider["description_key"]).strip() if provider.get("description_key") else None,
                placeholder_key=str(provider["placeholder_key"]).strip() if provider.get("placeholder_key") else None,
                see_all_label_key=str(provider["see_all_label_key"]).strip() if provider.get("see_all_label_key") else None,
            )
        if not prov.id:
            raise ValueError("SpotlightProvider requiert 'id'")
        self._providers[prov.id] = prov
        self.clear_query_cache()
        return prov

    def unregister_module(self, module_name: str) -> Dict[str, int]:
        removed_cmds = [cid for cid, cmd in self._commands.items() if cmd.module == module_name]
        for cid in removed_cmds:
            del self._commands[cid]
        removed_provs = [pid for pid, prov in self._providers.items() if prov.module == module_name]
        for pid in removed_provs:
            del self._providers[pid]
        self.clear_query_cache()
        return {"commands": len(removed_cmds), "providers": len(removed_provs)}

    def get_catalog_for_user(self, user: Optional[dict], lang: Optional[str] = None) -> Dict[str, Any]:
        commands: List[Dict[str, Any]] = []
        for cmd in sorted(self._commands.values(), key=lambda c: (-c.priority, c.title.lower())):
            if not _check_perm(user, cmd.required_permission, self.app):
                continue
            serialized = cmd.to_dict(user=user, app=self.app, lang=lang)
            if cmd.action_type == "subpage" and not serialized["children"]:
                continue
            commands.append(serialized)

        providers = [
            prov.to_meta(app=self.app, lang=lang)
            for prov in sorted(self._providers.values(), key=lambda p: (-p.priority, p.target_key))
            if _check_perm(user, prov.required_permission, self.app)
        ]

        return {
            "commands": commands,
            "providers": providers,
        }

    def _get_cached_query(self, cache_key: str) -> Optional[Dict[str, Any]]:
        now = time.monotonic()
        entry = self._query_cache.get(cache_key)
        if entry is None:
            return None
        expires_at, payload = entry
        if expires_at < now:
            self._query_cache.pop(cache_key, None)
            return None
        return payload

    def _set_cached_query(self, cache_key: str, payload: Dict[str, Any]) -> None:
        now = time.monotonic()
        if len(self._query_cache) >= MAX_LOCAL_CACHE_ENTRIES:
            expired = [k for k, (exp, _) in self._query_cache.items() if exp < now]
            for k in expired:
                self._query_cache.pop(k, None)
            if len(self._query_cache) >= MAX_LOCAL_CACHE_ENTRIES:
                self._query_cache.pop(next(iter(self._query_cache)), None)
        self._query_cache[cache_key] = (now + QUERY_CACHE_TTL_SECONDS, payload)

    async def query_providers(
        self,
        query: str,
        target: str = "",
        user: Optional[dict] = None,
        context: Optional[Dict[str, Any]] = None,
        lang: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Interroge uniquement le(s) provider(s) correspondant à `target` :
        - target='base.user' -> uniquement le provider dont target_key == 'base.user'
        - target='base'      -> uniquement les providers du module 'base' (bornés par sémaphore)
        - target=''          -> aucun fan-out DB (retourne vide)
        """
        started = time.perf_counter()
        cleaned_target = (target or "").strip().lower()
        cleaned_query = (query or "").strip()
        resolved_lang = (lang or (user or {}).get("language_code") or "fr").strip().lower()

        if not cleaned_target:
            return {"items": [], "took_ms": 0, "cached": False}

        user_id = str((user or {}).get("user_id") or "anon")
        cache_key = f"{user_id}|{resolved_lang}|{cleaned_target}|{cleaned_query.lower()}"
        cached = self._get_cached_query(cache_key)
        if cached is not None:
            return {**cached, "cached": True}

        has_filter = "." in cleaned_target
        matching: List[SpotlightProvider] = []
        for prov in sorted(self._providers.values(), key=lambda p: (-p.priority, p.target_key)):
            if not _check_perm(user, prov.required_permission, self.app):
                continue
            if has_filter:
                if prov.target_key == cleaned_target:
                    matching.append(prov)
            else:
                if prov.module.strip().lower() == cleaned_target:
                    matching.append(prov)

        if not matching:
            return {"items": [], "took_ms": 0, "cached": False}

        ctx = dict(context or {})
        ctx["target"] = cleaned_target
        ctx["lang"] = resolved_lang
        sem = asyncio.Semaphore(MAX_CONCURRENT_MODULE_PROVIDERS)

        async def _run_one(prov: SpotlightProvider) -> List[Dict[str, Any]]:
            prov_label = _translate(self.app, prov.module, prov.label_key, prov.label, resolved_lang)
            async with sem:
                try:
                    raw_results = await asyncio.wait_for(
                        prov.handler(cleaned_query, user or {}, {**ctx, "filter": prov.filter_name}),
                        timeout=prov.timeout_seconds,
                    )
                except asyncio.TimeoutError:
                    logger.warning("Spotlight provider '%s' timeout (> %.1fs)", prov.id, prov.timeout_seconds)
                    return []
                except Exception as exc:
                    logger.warning("Spotlight provider '%s' error: %s", prov.id, exc)
                    return []

            normalized: List[Dict[str, Any]] = []
            for idx, item in enumerate(raw_results or []):
                if not isinstance(item, dict) or not item.get("title"):
                    continue
                if not _check_perm(user, item.get("required_permission"), self.app):
                    continue
                normalized.append({
                    "id": str(item.get("id") or f"{prov.id}:{idx}"),
                    "module": prov.module,
                    "provider_id": prov.id,
                    "target": prov.target_key,
                    "title": str(item["title"]),
                    "subtitle": str(item.get("subtitle") or ""),
                    "badge": str(item.get("badge") or prov_label),
                    "icon": resolve_spotlight_icon(item.get("icon"), default_name=prov.icon or "search"),
                    "category": str(item.get("category") or prov_label),
                    "action_type": str(item.get("action_type") or "navigate"),
                    "url": item.get("url"),
                    "event_name": item.get("event_name"),
                    "event_detail": item.get("event_detail") or {},
                    "priority": int(item.get("priority", prov.priority)),
                })
            return normalized

        batches = await asyncio.gather(*(_run_one(p) for p in matching))
        items: List[Dict[str, Any]] = []
        for batch in batches:
            items.extend(batch)
        items.sort(key=lambda x: (-int(x.get("priority", 0)), str(x.get("title", "")).lower()))

        took_ms = int((time.perf_counter() - started) * 1000)
        payload = {"items": items[:25], "took_ms": took_ms}
        self._set_cached_query(cache_key, payload)
        return {**payload, "cached": False}
