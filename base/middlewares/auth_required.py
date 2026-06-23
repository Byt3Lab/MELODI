from core.routing.middleware import Middleware

class AuthRequiredMiddleware(Middleware):
    async def handler(self, request, response):
        user = router.get_session("user_payload")
        if not user:
            return await router.redirect("/login") 
        payload = json.loads(user)
        router.set_scope_attr("user_payload", payload)
