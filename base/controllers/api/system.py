import asyncio
import threading
from core.routing import Controller
from core.routing.request import Request
from core.routing.response import Response
from base.services.install_service import InstallService


class StatusController(Controller):
    async def handler(self, request: Request, response: Response):
        return response.render_json({"status": "Admin API is working!"})


class InstallAPIController(Controller):
    async def handler(self, request: Request, response: Response):
        data = request.json or {}
        install_service = InstallService(self)
        res = await install_service.install(data)
        return response.render_json(data=res.data), res.status_code


class NotFoundAPIController(Controller):
    async def handler(self, request: Request, response: Response):
        path = request.params.get("path", request.path)
        return response.render_json({"end_point_not_found": path}), 404


class RestartServerController(Controller):
    async def handler(self, request: Request, response: Response):
        await self.app.restart()
        return response.render_json({"status": "Server restarted"})


class TestAsyncController(Controller):
    async def handler(self, request: Request, response: Response):
        threading_name = threading.current_thread().name
        threading_id = threading.get_ident()
        start = __import__("time").perf_counter()
        await asyncio.sleep(3)
        end = __import__("time").perf_counter()
        duration = end - start
        return response.render_json({
            "start": start,
            "end": end,
            "duration": f"{duration:.2f}s",
            "thread_name": threading_name,
            "thread_id": threading_id,
        })
