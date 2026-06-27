from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService


class LoginAPIController(Controller):
    def __init__(self, router=None):
        super().__init__(router)
        self.user_service = UserService(self.module)

    async def handler(self, request: Request, response: Response):
        if request.method == "POST":
            data = request.json or {}
            username = data.get("username")
            password = data.get("password")

            user_has_auth = await self.user_service.authenticate(username=username, password=password)

            if user_has_auth:
                # TODO: implement JWT encoding in a dedicated service
                return response.render_json({"message": "Login successful", "user": user_has_auth}, status_code=200)

        return response.render_json({"message": "Login page"}), 404
