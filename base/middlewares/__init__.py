import json
from core.routing import Request, Response

async def auth_required_middleware(request: Request, response: Response):
    user = request.get_session("user_payload")
    if not user:
        return response.redirect("/admin/login") 
    payload = json.loads(user)
    request.data_context["user_payload"] = payload
    return None

async def guest_only_middleware(request, response):
    user = request.get_session("user_payload")
    if user:
        return response.redirect("/")
    return None
    
async def admin_only_middleware(request, response):
    user_raw = request.get_session("user_payload")
    if user_raw:
        user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
        if user and user.get("role") == "admin":
            return None
    return response.redirect("/")
