import json
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService
from core.routing import Request, Response

class AuthWebController:
    @staticmethod
    async def login(request: Request, response: Response):
        user_service = UserService(request.module)

        if request.method == "POST":
            form = request.form
            username = form.get("username")
            password = form.get("password")

            user_has_auth = await user_service.authenticate(username=username, password=password)

            if user_has_auth:
                if response.set_session("user_payload", json.dumps(user_has_auth)):
                    return response.redirect("/admin/base")

        return await response.render_template("login")

    @staticmethod
    async def register(request: Request, response: Response):
        return await response.render_template("register")

    @staticmethod
    async def logout(request: Request, response: Response):
        response.delete_session("user_payload")
        return response.redirect("/admin/login")

    @staticmethod
    async def install(request: Request, response: Response):
        return await response.render_template("install/install")
