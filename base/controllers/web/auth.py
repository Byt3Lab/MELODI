import json
from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService

class LoginController(Controller):
    async def handler(self, request: Request, response: Response):
        self.user_service = UserService(self.module)

        if request.method == "POST":
            form = request.form
            username = form.get("username")
            password = form.get("password")

            user_has_auth = await self.user_service.authenticate(username=username, password=password)

            if user_has_auth:
                if response.set_session("user_payload", json.dumps(user_has_auth)):
                    return response.redirect("/admin/base")

        return await response.render_template("login")


class RegisterController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("register")


class LogoutController(Controller):
    async def handler(self, request: Request, response: Response):
        response.delete_session("user_payload")
        return response.redirect("/admin/login")


class InstallController(Controller):
    async def handler(self, request: Request, response: Response):
        return await response.render_template("install/install")
