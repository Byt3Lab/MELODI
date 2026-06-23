import json
from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService


class LoginController(Controller):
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
                if response.set_session("user_payload", json.dumps(user_has_auth)):
                    return await response.redirect("/admin")

        return await response.render_template("base/login.html")


class RegisterController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/register.html")


class LogoutController(Controller):
    async def handler(self, request: Request, response: Response):
        self.router.delete_session("user_payload")
        return await response.redirect("/login")


class InstallController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("base/install/install.html")
