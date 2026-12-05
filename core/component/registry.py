from __future__ import annotations
from typing import TYPE_CHECKING, Any, Callable

if TYPE_CHECKING:
    from core import Application

class Registry:
    """
    Central Registry (Le Chef d'Orchestre)
    Decouples the Application Shell from the Modules.
    Manages Injection Zones (Ancres) where modules can inject configuration.
    Supports cross-module navigation nesting via parent_id.
    """
    def __init__(self, app: Application):
        self.app = app
        # Format: {"zone_name": {"module_name": [items or callables...]}}
        self.zones: dict[str, dict[str, list[dict | Callable]]] = {
            "navigation": {},
            "dashboard": {},
            "statusbar": {},
            "views": {}
        }
        self._url_permission_cache: dict[str, str | None] = {}

    def add_zone(self, zone: str):
        """
        Add a new zone to the registry.
        """
        if zone not in self.zones:
            self.zones[zone] = {}

    def remove_zone(self, zone: str):
        """
        Remove a zone from the registry.
        """
        if zone in self.zones:
            del self.zones[zone]

    def register(self, zone: str, module_name: str, item: dict | Callable):
        """
        Register a configuration item into a specific zone for a given module.
        """
        if zone not in self.zones:
            self.zones[zone] = {}
        
        if module_name not in self.zones[zone]:
            self.zones[zone][module_name] = []

        if isinstance(item, dict):
            item_key = item.get("id") or item.get("title") or item.get("label")
            if item_key:
                for idx, existing in enumerate(self.zones[zone][module_name]):
                    if isinstance(existing, dict):
                        existing_key = existing.get("id") or existing.get("title") or existing.get("label")
                        if existing_key == item_key:
                            self.zones[zone][module_name][idx] = item
                            return
            
        self.zones[zone][module_name].append(item)

    def unregister(self, module_name: str):
        """
        Remove all configuration items associated with a given module across all zones.
        Called when a module is uninstalled or disabled.
        """
        for zone_name in self.zones:
            if module_name in self.zones[zone_name]:
                del self.zones[zone_name][module_name]

    def get_zone(self, zone: str, **context) -> list[dict]:
        """
        Retrieve all items mapped to a specific zone, sorted by priority (if provided).
        Evaluates callbacks dynamically, then resolves parent_id references to create
        a nested navigation tree (cross-module injection).
        """
        if zone not in self.zones:
            return []

        all_items = []
        for module_name, items in self.zones[zone].items():
            for item in items:
                try:
                    # Evaluate the item if it's a callback function
                    evaluated_item = item(**context) if callable(item) else item
                    
                    if evaluated_item is None:
                        continue
                        
                    # Callbacks can return a single dict or a list of dicts
                    raw_list = evaluated_item if isinstance(evaluated_item, list) else ([evaluated_item] if isinstance(evaluated_item, dict) else [])
                    for dict_item in raw_list:
                        if isinstance(dict_item, dict):
                            item_copy = dict(dict_item)
                            comp = item_copy.get("component")
                            if callable(comp):
                                try:
                                    item_copy["component"] = comp(**context)
                                except TypeError:
                                    item_copy["component"] = comp()
                            all_items.append(item_copy)
                except Exception as e:
                    print(f"Error evaluating registry item in module {module_name} for zone {zone}: {e}")

        # Sort by priority, highest first (default 0)
        all_items = sorted(all_items, key=lambda x: x.get("priority", 0), reverse=True)

        # --- Navigation Hook: parent_id merging & RBAC filtering ---
        if zone == "navigation":
            all_items = self._resolve_parent_ids(all_items)
            user = context.get("user")
            if user is None:
                try:
                    from quart import session
                    import json
                    raw = session.get("user_payload")
                    if raw:
                        user = json.loads(raw) if isinstance(raw, str) else raw
                except Exception:
                    pass
            if user is not None:
                all_items = self._filter_navigation_items(all_items, user)
        elif zone in ("dashboard", "statusbar"):
            user = context.get("user")
            if user is None:
                try:
                    from quart import session
                    import json
                    raw = session.get("user_payload")
                    if raw:
                        user = json.loads(raw) if isinstance(raw, str) else raw
                except Exception:
                    pass
            if user is not None:
                all_items = [item for item in all_items if self._is_nav_item_authorized(item, user)]

        return all_items

    def _resolve_url_permission(self, url: str | None) -> str | None:
        """
        Inspects the admin router to discover the __required_permission__ of a route controller.
        Caches the result for performance.
        """
        if not url or not isinstance(url, str):
            return None
        if url in self._url_permission_cache:
            return self._url_permission_cache[url]

        perm = None
        if url.startswith("/admin/") or url == "/admin" or url.startswith("admin/"):
            admin_path = url[7:] if url.startswith("/admin/") else (url[6:] if url.startswith("admin/") else "")
            admin_path = admin_path.split("?")[0]
            if hasattr(self.app, "admin_router") and self.app.admin_router:
                try:
                    controller, _, _, _ = self.app.admin_router.match(admin_path, "GET")
                    if controller:
                        perm = getattr(controller, "__required_permission__", None)
                except Exception:
                    perm = None

        self._url_permission_cache[url] = perm
        return perm

    def _is_nav_item_authorized(self, item: dict, user: dict | None) -> bool:
        """
        Checks whether the given user is authorized to view / interact with a navigation item.
        """
        if not user:
            return False
        if user.get("is_sudo"):
            return True

        # 1. Role verification
        req_role = item.get("required_role")
        if req_role:
            user_roles = list(user.get("roles") or [])
            if isinstance(user_roles, str):
                user_roles = [user_roles]
            single_role = user.get("role")
            if single_role and single_role not in user_roles:
                user_roles.append(single_role)
            if req_role not in user_roles:
                return False

        # 2. Permission verification (explicit or auto-detected from route)
        req_perm = item.get("required_permission") or item.get("permission")
        if not req_perm:
            req_perm = self._resolve_url_permission(item.get("url"))

        if req_perm:
            from core.utils.permissions import check_user_permission
            if isinstance(req_perm, list):
                # Mode ANY: user must have at least one of the permissions
                if not any(check_user_permission(user, p, self.app) for p in req_perm):
                    return False
            elif isinstance(req_perm, str):
                if not check_user_permission(user, req_perm, self.app):
                    return False

        return True

    def _filter_navigation_items(self, items: list[dict], user: dict | None) -> list[dict]:
        """
        Recursively filters navigation items based on user roles and permissions.
        Prunes empty parent categories whose children are all unauthorized.
        """
        if not user:
            return []
        if user.get("is_sudo"):
            return items

        filtered = []
        for item in items:
            item_copy = dict(item)
            raw_children = item_copy.get("children") or []
            filtered_children = self._filter_navigation_items(raw_children, user) if raw_children else []
            item_copy["children"] = filtered_children

            is_container = not item_copy.get("url") or item_copy.get("url") in ["#", ""]
            is_auth = self._is_nav_item_authorized(item_copy, user)

            if is_container:
                if filtered_children:
                    filtered.append(item_copy)
            else:
                if is_auth:
                    filtered.append(item_copy)
                elif filtered_children:
                    # Parent URL not directly authorized, but some sub-items are authorized.
                    # Retain as container item with neutral URL.
                    item_copy["url"] = None
                    filtered.append(item_copy)

        return filtered

    def _resolve_parent_ids(self, items: list[dict]) -> list[dict]:
        """
        Post-processing step: items with a 'parent_id' are removed from the root
        and injected into the 'children' list of the item whose 'id' matches parent_id.
        Allows cross-module navigation injection without editing another module's code.
        """
        # Build an index: id -> item for fast lookup
        id_index: dict[str, dict] = {}
        for item in items:
            nav_id = item.get("id")
            if nav_id:
                if "children" not in item:
                    item["children"] = []
                id_index[nav_id] = item

        # Separate root items from injected (parent_id) items
        root_items = []
        pending = []

        for item in items:
            if item.get("parent_id"):
                pending.append(item)
            else:
                root_items.append(item)

        # Inject pending items into their parent's children list
        for item in pending:
            parent_id = item["parent_id"]
            parent = id_index.get(parent_id)
            if parent is not None:
                parent.setdefault("children", []).append(item)
            else:
                # Parent not found: fall back to root level with a warning
                print(f"[Registry] Warning: parent_id='{parent_id}' not found. Adding to root.")
                root_items.append(item)

        return root_items
