from __future__ import annotations
from typing import TYPE_CHECKING

from quart import render_template, render_template_string, jsonify, redirect, send_file, make_response, session, abort as quart_abort

if TYPE_CHECKING:
    from core.module import Module
    from core.page_builder import Page

class Response:
    def __init__(self):
        self.status = 200
        self.headers = {}
        self.cookies = []
        self.module:Module|None = None
        self.session = session
        self.global_template_context = {}
        
    def set_module(self, module:Module):
        self.module = module

    async def render_page(self, page:Page, inject_permissions: bool | list[str] | str | None = None):
        if self.module and self.module.app:
            self.global_template_context.update(getattr(self.module.app, "default_global_template_context", {}))
            if getattr(self.module.app, "running_config", None):
                self.global_template_context.setdefault("running_config", self.module.app.running_config)
            ws_port = getattr(self.module.app, "websocket_port", None) or (self.module.app.running_config.get("websocket_port") if getattr(self.module.app, "running_config", None) else None)
            if ws_port:
                self.global_template_context["websocket_port"] = ws_port
        if self.module:
            page.module_name = page.module_name or getattr(self.module, "name", None)
            self.global_template_context.setdefault("current_module", getattr(self.module, "name", None))
            self.global_template_context.setdefault("module_name", getattr(self.module, "name", None))
            self.global_template_context.update(getattr(self.module, "module_template_context", {}))

        # Inject theme preference from session if set
        try:
            user_theme = self.session.get("theme")
            if user_theme:
                self.global_template_context.setdefault("theme", user_theme)
        except Exception:
            pass

        # Resolve current active language
        active_lang = "fr"
        try:
            active_lang = self.session.get("lang")
        except Exception:
            active_lang = None
        if not active_lang and self.module and self.module.app and hasattr(self.module.app, "config"):
            active_lang = getattr(self.module.app.config, "LANG", "fr")
        if not active_lang:
            active_lang = "fr"

        self.global_template_context["current_lang"] = active_lang

        # Inject available languages list for language switcher
        try:
            available_langs = []
            if self.module and self.module.app:
                base_mod = self.module.app.module_manager.modules.get("base")
                if base_mod and hasattr(base_mod, "translation") and base_mod.translation:
                    available_langs = base_mod.translation.list_available_languages()
            self.global_template_context["available_languages"] = available_langs
        except Exception:
            self.global_template_context["available_languages"] = []

        # Inject available themes list for theme switcher
        try:
            from core.page_builder.theme import theme_manager
            self.global_template_context["available_themes"] = theme_manager.list_themes()
        except Exception:
            self.global_template_context["available_themes"] = []

        # Build dynamic translation helper t() and _()
        def t_helper(key: str, default: str | None = None, module: str | None = None, filename: str | None = None, lang: str | None = None, context: dict | None = None):
            target_lang = lang or active_lang
            def _call_mod_t(target_mod, k, d, fn, lg, ctx):
                try:
                    return target_mod.t(k, default=d, filename=fn, lang=lg, context=ctx)
                except TypeError:
                    # Rétrocompatibilité si un ancien module ou mock n'accepte pas encore 'context'
                    res = target_mod.t(k, default=d, filename=fn, lang=lg)
                    from core.utils.translation import interpolate
                    return interpolate(str(res), ctx)

            # 1. Target requested module if provided
            if module and self.module and self.module.app:
                mod_instance = self.module.app.module_manager.modules.get(module)
                if mod_instance:
                    return _call_mod_t(mod_instance, key, default, filename, target_lang, context)

            # 1b. Auto-detect module from dotted key (e.g. "example_supplier.order_btn")
            if "." in key and self.module and self.module.app:
                prefix, subkey = key.split(".", 1)
                mod_instance = self.module.app.module_manager.modules.get(prefix)
                if mod_instance:
                    val = _call_mod_t(mod_instance, key, None, filename, target_lang, context)
                    if val is not None and val != key:
                        return val
                    val_sub = _call_mod_t(mod_instance, subkey, None, filename, target_lang, context)
                    if val_sub is not None and val_sub != subkey:
                        return val_sub

            # 2. Try current module
            if self.module:
                val = _call_mod_t(self.module, key, None, filename, target_lang, context)
                if val is not None and val != key:
                    return val

            # 3. Fallback to base module
            if self.module and self.module.app:
                base_mod = self.module.app.module_manager.modules.get("base")
                if base_mod and base_mod != self.module:
                    val = _call_mod_t(base_mod, key, None, filename, target_lang, context)
                    if val is not None and val != key:
                        return val

            from core.utils.translation import interpolate
            fallback_val = default if default is not None else key
            return interpolate(str(fallback_val), context)

        def gettext_helper(text: str, default: str | None = None, context: dict | None = None):
            return t_helper(key=text, default=default or text, context=context)

        self.global_template_context["t"] = t_helper
        self.global_template_context["_"] = gettext_helper

        from core.utils.url import _url
        self.global_template_context["_url"] = _url

        # Inject base user context dynamically
        if self.module and self.module.app:
            base_mod = self.module.app.module_manager.modules.get("base")
            if base_mod and hasattr(base_mod, "inject_user_context"):
                user_context = await base_mod.inject_user_context()
                self.global_template_context.update(user_context)
                
        if inject_permissions is not None:
            page.inject_permissions(inject_permissions)

        page.update_context(self.global_template_context)
        return await page.render(inject_permissions=inject_permissions)

    def render_json(self, data: dict, status_code: int | None = None):
        res = jsonify(data)
        if status_code is not None:
            self.status = status_code
            if hasattr(res, "status_code"):
                res.status_code = status_code
        return res

    def redirect(self, location: str):
        return redirect(location)

    async def make_response(self, content, status: int = None, headers: dict = None):
        """Create a response object. Supports (content), (content, status), 
        or (content, status, headers) signatures."""
        res = await make_response(content)
        if status is not None:
            res.status_code = status
        if headers:
            for key, value in headers.items():
                res.headers[key] = value
        return res

    async def abort(self, status_code: int, message: str = ""):
        """Abort the request with a given status code and message."""
        quart_abort(status_code, message)

    def set_header(self, key: str, value: str):
        self.headers[key] = value

    def set_cookie(self, key: str, value: str, max_age: int = 60*60*24*7, **kwargs):
        self.cookies.append((key, value, {"max_age": max_age, **kwargs}))

    def delete_cookie(self, key: str):
        self.cookies.append((key, "", {"max_age": 0}))

    def set_status(self, status: int):
        self.status = status

    async def send_file(self, path: str):
        return await send_file(path)

    def send_data(self, data: str):
        return data

    def send_json(self, data: dict, status: int = None):
        if status is not None:
            self.status = status
        try:
            res = jsonify(data)
            if status is not None and hasattr(res, "status_code"):
                res.status_code = status
            return res
        except RuntimeError:
            from core.adapters.json_provider import fast_json_dumps
            return fast_json_dumps(data)

    def set_session(self, key: str, value):
        session[key] = value
        return True

    def delete_session(self, key: str):
        session.pop(key, None)

    async def send_response(self, response):
        # make_response can take a string, dictionary, or a response object
        res = await make_response(response)
        res.status_code = self.status
        for key, value in self.headers.items():
            res.headers[key] = value
        for key, value, kwargs in self.cookies:
            res.set_cookie(key, value, **kwargs)
        return res