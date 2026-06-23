from core.routing import APIController
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService


class LoginAPIController(APIController):
    def __init__(self, router):
        super().__init__(router)
        self.user_service = UserService(module=self.module)

    async def handler(self, request: Request, response: Response):
        if request.method == "POST":
            data = request.json or {}
            username = data.get("username")
            password = data.get("password")

            user_has_auth = await self.user_service.authenticate(username=username, password=password)

            if user_has_auth:
                token = self.router.jwt_encode(user_has_auth)
                return self.router.render_json({"message": "Login successful", "token": token}, status_code=200)

        return self.router.render_json({"message": "Login page"}, status_code=404)
