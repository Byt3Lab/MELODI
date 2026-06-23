import json
from core.routing import WebController
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService


class LoginController(WebController):
    def __init__(self, router):
        super().__init__(router)
        self.user_service = UserService(module=self.module)

    async def handler(self, request: Request, response: Response):
        if request.method == "POST":
            form = request.form
            username = form.get("username")
            password = form.get("password")

            user_has_auth = await self.user_service.authenticate(username=username, password=password)

            if user_has_auth:
                if self.router.set_session("user_payload", json.dumps(user_has_auth)):
                    return await self.router.redirect("/admin")

        return await response.render_template("base/login.html")


class RegisterController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/register.html")


class LogoutController(WebController):
    async def handler(self, request: Request, response: Response):
        self.router.delete_session("user_payload")
        return await self.router.redirect("/login")


class InstallController(WebController):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/install/install.html")
