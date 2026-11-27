import pytest
from core.routing import Router, Dispatcher, AdminRouter, AdminDispatcher, Request, Response


def test_unified_router_aliases():
    """Vérifie que les alias AdminRouter et AdminDispatcher pointent bien vers Router et Dispatcher."""
    assert AdminRouter is Router
    assert AdminDispatcher is Dispatcher


def test_static_route_matching():
    router = Router(id="test_admin")

    async def dashboard_controller(request, response):
        return "dashboard"

    router.add_route("/dashboard", controller=dashboard_controller, methods=["GET"])

    # Vérifie que la route statique est indexée dans static_routes pour l'accès O(1)
    assert "/dashboard" in router.static_routes["GET"]

    controller, params, middlewares, options, module = router.match("/dashboard", "GET")
    assert controller is dashboard_controller
    assert params == {}
    assert middlewares == []


def test_dynamic_route_matching():
    router = Router(id="test_dynamic")

    async def user_detail_controller(request, response):
        return f"user {request.params.get('id')}"

    router.add_route("/users/<int:id>", controller=user_detail_controller, methods=["GET"])

    # Vérifie qu'une route dynamique n'est pas dans static_routes
    assert "/users/<int:id>" not in router.static_routes["GET"]

    controller, params, middlewares, options, module = router.match("/users/42", "GET")
    assert controller is user_detail_controller
    assert params == {"id": "42"}


def test_nested_child_routers_static_and_dynamic():
    parent_router = Router(id="parent")
    child_router = Router(id="child")

    async def child_static(request, response):
        return "child_static"

    async def child_dynamic(request, response):
        return "child_dynamic"

    child_router.add_route("/info", controller=child_static, methods=["GET"])
    child_router.add_route("/items/<item_slug>", controller=child_dynamic, methods=["GET"])

    parent_router.add_router(child_router, url_prefix="submodule")

    # Match route statique enfant
    ctrl, params, _, _, _ = parent_router.match("/submodule/info", "GET")
    assert ctrl is child_static
    assert params == {}

    # Match route dynamique enfant
    ctrl, params, _, _, _ = parent_router.match("/submodule/items/my-product", "GET")
    assert ctrl is child_dynamic
    assert params == {"item_slug": "my-product"}


@pytest.mark.anyio
async def test_dispatcher_execution():
    from core.application import Application

    app = Application()
    router = Router(id="test_exec")

    executed_middleware = []

    async def sample_middleware(request, response):
        executed_middleware.append("middleware_hit")
        return None

    async def sample_controller(request, response):
        return response.send_json({"user_id": request.params.get("user_id"), "status": "ok"})

    router.add_route(
        "/api/users/<int:user_id>",
        controller=sample_controller,
        methods=["GET"],
        middlewares=[sample_middleware]
    )

    dispatcher = Dispatcher(app, router=router, type_dispatcher="api")

    async with app.server.app.test_request_context("/api/users/99", method="GET"):
        req = Request()
        res = Response()
        result = await dispatcher.dispatch("/api/users/99", req, res)

    assert "middleware_hit" in executed_middleware
    assert req.params == {"user_id": "99"}
