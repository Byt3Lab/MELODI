from core.routing.middleware import Middleware
import json

class AuthRequiredMiddleware(Middleware):
    async def handler(self, request, response):
        user = request.get_session("user_payload")
        if not user:
            return response.redirect("/admin/login") 
        payload = json.loads(user)
        request.data_context["user_payload"] = payload
        return None
