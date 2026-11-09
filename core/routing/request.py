from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.module import Module
    from core import Application
    from core.routing import Router
    from core.routing import AdminRouter

class Request:
    def __init__(self):
        self.type_request = "web"  # "web" or "api"
        self.params = {}
        self.options = {}
        self.query = {}
        self.body = {}
        self.headers = {}
        self.method = ""
        self.path = ""
        self.original_path = ""
        self.url = ""
        self.host = ""
        self.port = ""
        self.scheme = ""
        self.user_agent = ""
        self.referrer = ""
        self.cookies = {}
        self.files = {}
        self.json = {}
        self.form = {}
        self.remote_addr = ""
        self.remote_port = ""
        self.remote_host = ""
        self.remote_user = ""
        self.remote_password = ""
        self.module:Module|None = None
        self.app:Application|None = None
        self.router:Router|AdminRouter|None = None
        self.session = None
        self.data_context = {}
        
    async def init_set(self):
        from quart import request, session

        self.query = request.args
        self.headers = request.headers
        self.method = request.method.upper()
        self.path = request.path
        self.url = request.url
        self.host = request.host
        self.port = getattr(request, 'port', "")
        self.scheme = request.scheme
        self.user_agent = request.user_agent
        self.referrer = request.referrer
        self.cookies = request.cookies
        self.files = await request.files
        self.json = await request.get_json(silent=True) or {}
        self.form = await request.form
        self.session = session
        
        # Safe access to remote information
        self.remote_addr = getattr(request, 'remote_addr', "")
        self.remote_port = getattr(request, 'remote_port', "")
        self.remote_host = getattr(request, 'remote_host', "")
        self.remote_user = getattr(request, 'remote_user', "")
        self.remote_password = getattr(request, 'remote_password', "")

    def get_params(self):
        return self.params

    def get_query(self):
        return self.query

    def get_body(self):
        return self.body

    def get_session(self, key:str, default=None):
        if self.session is None:
            return default
        return self.session.get(key, default)

    def get_cookie(self, key:str, default=None):
        if self.cookies is None:
            return default
        return self.cookies.get(key, default)

    def get_headers(self):
        return self.headers

    def get_method(self):
        return self.method

    def get_path(self):
        return self.path

    def get_url(self):
        return self.url

    def get_host(self):
        return self.host

    def get_port(self):
        return self.port

    def get_scheme(self):
        return self.scheme

    def get_user_agent(self):
        return self.user_agent

    def get_referrer(self):
        return self.referrer

    def get_cookies(self):
        return self.cookies

    def get_files(self):
        return self.files

    def get_json(self):
        return self.json

    def get_form(self):
        return self.form

    def get_remote_addr(self):
        return self.remote_addr

    def get_remote_port(self):
        return self.remote_port

    def get_remote_host(self):
        return self.remote_host

    def get_remote_user(self):
        return self.remote_user

    def get_remote_password(self):
        return self.remote_password

    def get_admin_layout(self, content:Component):
        return self.module.app.component_registry.get("base", "admin_layout", content)

    def get_base_layout(self, content:Component):
        return self.module.app.component_registry.get("base", "base_layout").add(content)