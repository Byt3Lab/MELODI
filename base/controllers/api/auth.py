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
