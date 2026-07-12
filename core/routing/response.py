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

    async def render_page(self, page:Page):
        self.global_template_context.update(self.module.app.default_global_template_context)
        self.global_template_context.update(self.module.module_template_context)
        
        # Inject base user context dynamically
        if self.module and self.module.app:
            base_mod = self.module.app.module_manager.modules.get("base")
            if base_mod and hasattr(base_mod, "inject_user_context"):
                user_context = await base_mod.inject_user_context()
                self.global_template_context.update(user_context)
                
        page.update_context(self.global_template_context)
        return await page.render()

    async def render_template(self, template: str, **context):
        print(f'In render_template, self.module is {self.module}')
        if self.module:
            print(f'Using module {self.module.dirname} for {template}'); template = f"{self.module.dirname}/{template}"
        if not template.endswith(".html"):
            template += ".html"
        return await render_template(template, **context)

    async def render_template_string(self, template: str, **context):
        return await render_template_string(template, **context)

    def render_json(self, data: dict, status_code: int | None = None):
        if status_code is not None:
            self.status = status_code
        return jsonify(data)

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

    def send_json(self, data: dict):
        return jsonify(data)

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