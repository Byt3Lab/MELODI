import json
from core.routing import Request, Response
from base.repositories.branch_repository import BranchRepository

class BranchesAPIController:
    @staticmethod
    async def get_branches(request: Request, response: Response):
        """
        GET /api/base/branches
        Renvoie la liste des agences d'exploitation accessibles.
        """
        try:
            module = getattr(request, 'module', None)
            if not module and hasattr(request, 'app') and request.app:
                module = request.app.module_manager.modules.get("base")

            repo = BranchRepository(module)
            all_branches = await repo.get_all_branches()

            user_raw = request.get_session("user_payload") if hasattr(request, 'get_session') else None
            user = json.loads(user_raw) if isinstance(user_raw, str) else (user_raw or {})

            if user.get("is_sudo") or not user.get("branches"):
                accessible_branches = all_branches
            else:
                user_branch_ids = {b.get("id") or b.get("branch_id") for b in user.get("branches", [])}
                accessible_branches = [b for b in all_branches if b.branch_id in user_branch_ids or getattr(b, "id", None) in user_branch_ids]
                if not accessible_branches:
                    accessible_branches = all_branches

            data = [
                {
                    "branch_id": b.branch_id,
                    "name": b.name,
                    "code": getattr(b, "code", None) or ""
                }
                for b in accessible_branches
                if getattr(b, "is_active", True)
            ]

            return response.send_json({
                "success": True,
                "data": data
            })
        except Exception as e:
            import traceback
            traceback.print_exc()
            return response.send_json({
                "success": False,
                "error": str(e),
                "data": []
            })
