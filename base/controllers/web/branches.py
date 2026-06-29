from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.branch_repository import BranchRepository
from base.repositories.contact_repository import ContactRepository
import uuid
from quart import request as quart_req
import json

class BranchesWebController:
    @staticmethod
    @require_permission("base.branches:read")
    async def admin_branches(request: Request, response: Response):
        repo = BranchRepository(request.module)
        branches = await repo.get_all_branches()
        branch_types = request.module.app.get_branch_types()
        return await response.render_template("admin_branches", branches=branches, branch_types=branch_types)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_add_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        contact_repo = ContactRepository(request.module)
        
        if quart_req.method == "POST":
            form = await quart_req.form
            user_raw = request.get_session("user_payload")
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            
            branch_types = request.module.app.get_branch_types()
            selected_types = [t.name for t in branch_types if form.get(t.name) == "on"]
            types_str = ",".join(selected_types)
            legacy_type = selected_types[0] if selected_types else "branch"

            data = {
                "branch_id": str(uuid.uuid4()),
                "code": form.get("code"),
                "name": form.get("name"),
                "description": form.get("description") or None,
                "type": legacy_type,
                "types": types_str,
                "parent_branch_id": form.get("parent_branch_id") or None,
                "manager_contact_id": form.get("manager_contact_id") or None,
                "email": form.get("email") or None,
                "phone": form.get("phone") or None,
                "country": form.get("country") or None,
                "state": form.get("state") or None,
                "city": form.get("city") or None,
                "zip_code": form.get("zip_code") or None,
                "street": form.get("street") or None,
                "street2": form.get("street2") or None,
                "latitude": float(form.get("latitude")) if form.get("latitude") else None,
                "longitude": float(form.get("longitude")) if form.get("longitude") else None,
                "is_active": form.get("is_active") != "off",
                "created_by": user.get("user_id") if user else None
            }
            
            await repo.create_branch(data)
            return response.redirect("/admin/base/branches")

        all_branches = await repo.get_all_branches()
        all_contacts = await contact_repo.get_all_contacts()
        branch_types = request.module.app.get_branch_types()
        return await response.render_template("admin_edit_branch", branch=None, branches=all_branches, contacts=all_contacts, branch_types=branch_types)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_edit_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        contact_repo = ContactRepository(request.module)
        branch_id = request.query.get("branch_id") or request.form.get("branch_id")
        branch = await repo.get_branch_by_id(branch_id)
        
        if not branch:
            return await response.abort(404, "Agence non trouvée")

        if quart_req.method == "POST":
            form = await quart_req.form
            
            branch_types = request.module.app.get_branch_types()
            selected_types = [t.name for t in branch_types if form.get(t.name) == "on"]
            types_str = ",".join(selected_types)
            legacy_type = selected_types[0] if selected_types else "branch"

            data = {
                "code": form.get("code"),
                "name": form.get("name"),
                "description": form.get("description") or None,
                "type": legacy_type,
                "types": types_str,
                "parent_branch_id": form.get("parent_branch_id") or None,
                "manager_contact_id": form.get("manager_contact_id") or None,
                "email": form.get("email") or None,
                "phone": form.get("phone") or None,
                "country": form.get("country") or None,
                "state": form.get("state") or None,
                "city": form.get("city") or None,
                "zip_code": form.get("zip_code") or None,
                "street": form.get("street") or None,
                "street2": form.get("street2") or None,
                "latitude": float(form.get("latitude")) if form.get("latitude") else None,
                "longitude": float(form.get("longitude")) if form.get("longitude") else None,
                "is_active": form.get("is_active") != "off"
            }
            
            await repo.update_branch(branch_id, data)
            return response.redirect("/admin/base/branches")

        all_branches = await repo.get_all_branches()
        all_contacts = await contact_repo.get_all_contacts()
        branch_types = request.module.app.get_branch_types()
        return await response.render_template("admin_edit_branch", branch=branch, branches=all_branches, contacts=all_contacts, branch_types=branch_types)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_delete_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        branch_id = request.query.get("branch_id") or request.form.get("branch_id")
        await repo.delete_branch(branch_id)
        return response.redirect("/admin/base/branches")

    @staticmethod
    async def admin_switch_branch(request: Request, response: Response):
        form = await quart_req.form
        branch_id = form.get("branch_id")
        
        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
        
        if user:
            user_branches = user.get("branches", [])
            if branch_id in user_branches or user.get("is_sudo"):
                user["active_branch"] = branch_id
                request.set_session("user_payload", json.dumps(user))
                
        referrer = quart_req.headers.get("Referer", "/admin")
        return response.redirect(referrer)
