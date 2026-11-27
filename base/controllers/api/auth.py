from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService
from core.routing import Request, Response

class AuthAPIController:
    @staticmethod
    async def login_api(request: Request, response: Response):
        if request.method == "POST":
            user_service = UserService(request.module)
            data = request.json or {}
            username = data.get("username")
            password = data.get("password")

            user_has_auth = await user_service.authenticate(username=username, password=password)

            if user_has_auth:
                # TODO: implement JWT encoding in a dedicated service
                return response.render_json({"message": "Login successful", "user": user_has_auth}, status_code=200)

        return response.render_json({"message": "Login page"}), 404

    @staticmethod
    async def jwt_login_api(request: Request, response: Response):
        if request.method == "POST":
            target_module = request.module
            if target_module is None and getattr(request, "app", None) and hasattr(request.app, "module_manager"):
                target_module = request.app.module_manager.modules.get("base")
            user_service = UserService(target_module)
            data = request.json or {}
            username = data.get("username")
            password = data.get("password")

            user_has_auth = await user_service.authenticate(username=username, password=password)

            if user_has_auth:
                from core.utils.jwt import JwtUtils
                token_payload = {
                    "user_id": user_has_auth.get("user_id"),
                    "username": user_has_auth.get("username"),
                    "is_sudo": user_has_auth.get("is_sudo", False)
                }
                token = JwtUtils.encode(token_payload)
                return response.render_json({"message": "Login successful", "token": token, "user": user_has_auth}, status_code=200)
            
            return response.render_json({"error": "Identifiants invalides"}, status_code=401)

        return response.render_json({"message": "API Login endpoint"}), 405

    @staticmethod
    async def me_api(request: Request, response: Response):
        user_payload = request.data_context.get("user_payload") if hasattr(request, "data_context") else None
        return response.render_json({"user": user_payload}, status_code=200)
