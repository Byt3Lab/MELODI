import asyncio
import threading
from core.routing import APIController
from core.routing.request import Request
from core.routing.response import Response
from base.services.install_service import InstallService


class StatusController(APIController):
    async def handler(self, request: Request, response: Response):
        return self.router.render_json({"status": "Admin API is working!"}, status_code=200)


class InstallAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        data = request.json or {}
        install_service = InstallService(self)
        res = await install_service.install(data)
        return self.router.render_json(data=res.data, status_code=res.status_code)


class NotFoundAPIController(APIController):
    async def handler(self, request: Request, response: Response):
        path = request.params.get("path", request.path)
        return self.router.render_json({"end_point_not_found": path}, status_code=404)


class RestartServerController(APIController):
    async def handler(self, request: Request, response: Response):
        await self.app.restart()
        return self.router.render_json({"status": "Server restarted"})


class TestAsyncController(APIController):
    async def handler(self, request: Request, response: Response):
        threading_name = threading.current_thread().name
        threading_id = threading.get_ident()
        start = __import__("time").perf_counter()
        await asyncio.sleep(3)
        end = __import__("time").perf_counter()
        duration = end - start
        return self.router.render_json({
            "start": start,
            "end": end,
            "duration": f"{duration:.2f}s",
            "thread_name": threading_name,
            "thread_id": threading_id,
        })
