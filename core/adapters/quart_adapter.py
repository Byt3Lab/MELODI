# adapters/quart_adapter.py
from quart import Quart, Blueprint, send_from_directory, Request
from .web_server_interface import WebServerInterface

class QuartAdapter(WebServerInterface):
    def __init__(self):
        import os
        self.app = Quart(__name__, template_folder='.')
        self.app.secret_key = ''  # Set a secret key for session management
        self.app.config['MAX_CONTENT_LENGTH'] = 512 * 1024 * 1024  # 512MB limit for uploads
        # Hardened session cookie defaults
        self.app.config['SESSION_COOKIE_HTTPONLY'] = True
        self.app.config['SESSION_COOKIE_SAMESITE'] = os.environ.get('MELODI_COOKIE_SAMESITE', 'Lax')
        if os.environ.get('MELODI_COOKIE_SECURE', '').strip().lower() in ('1', 'true', 'yes'):
            self.app.config['SESSION_COOKIE_SECURE'] = True

        @self.app.after_request
        async def _apply_security_headers(response):
            response.headers.setdefault('X-Content-Type-Options', 'nosniff')
            response.headers.setdefault('X-Frame-Options', 'SAMEORIGIN')
            response.headers.setdefault('Referrer-Policy', 'strict-origin-when-cross-origin')
            response.headers.setdefault('Permissions-Policy', 'geolocation=(), microphone=(), camera=()')
            if os.environ.get('MELODI_ENV', '').strip().lower() == 'prod':
                response.headers.setdefault('Strict-Transport-Security', 'max-age=31536000; includeSubDomains')
            return response

        from core.adapters.json_provider import install_json_provider
        self.json_engine = install_json_provider(self.app)
        from core.utils.url import _url
        self.app.jinja_env.globals["_url"] = _url

    def add_route(self, path: str, handler, methods=None):
        self.app.route(path, methods=methods or ["GET"])(handler)

    def run(self, host="127.0.0.1", port=5000):
        self.app.run(host=host, port=port)

    def clear(self):
        self.app.view_functions.clear()
        self.app.url_map._rules.clear()

    def send_from_directory(self, name: str, path_directory: str, prefix_path: str):
        import uuid
        name = name + uuid.uuid4().__str__()
        async def handler(filename):
            return await send_from_directory(path_directory, filename)
        
        bp = Blueprint(name, __name__)
        bp.route(f'/{prefix_path}/<path:filename>')(handler)
        self.app.register_blueprint(bp)

    def serve_static_directory(self, name: str, path_directory: str, prefix_path: str):
        prefix_path = f'static/{prefix_path}'
        name = "_static_" + name
        self.send_from_directory(name, path_directory, prefix_path)

    def serve_static_templates_melodijs_directory(self, name: str, path_directory: str, prefix_path: str):
        prefix_path = f'melodijs/{prefix_path}'
        name = "_melodijs_" + name
        self.send_from_directory(name, path_directory, prefix_path)
    
    def before_request(self):
        def decorator(f):
            self.app.before_request(f)
        return decorator

    def after_request(self):
        def decorator(f):
            self.app.after_request(f)
        return decorator
    
    def add_template_directory(self, module_name:str, template_folder:str=None):
        import uuid
        bp_name = f"{module_name}_templates_loader" + uuid.uuid4().__str__()
        dummy_bp = Blueprint(bp_name, __name__, template_folder=template_folder)
        self.app.register_blueprint(dummy_bp)

    def add_router(self, router: Blueprint, url_prefix: str = ""):
        if router.name in self.app.blueprints:
            return
        self.app.register_blueprint(router, url_prefix=url_prefix)

    def add_error_handler(self, error_code, handler):
        pass