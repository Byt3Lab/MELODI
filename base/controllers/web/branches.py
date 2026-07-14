import json
from base.repositories.branch_repository import BranchRepository
from base.repositories.contact_repository import ContactRepository
import uuid

from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout

class BranchesWebController:
    @staticmethod
    @require_permission("base.branches:read")
    async def admin_branches(request: Request, response: Response):
        repo = BranchRepository(request.module)
        
        search = request.query.get("search")
        b_type = request.query.get("type")
        status = request.query.get("status")
        country = request.query.get("country")
        currency = request.query.get("currency")
        
        filters = {}
        if search: filters["search"] = search
        if b_type: filters["type"] = b_type
        if status: filters["status"] = status
        if country: filters["country"] = country
        if currency: filters["currency"] = currency
        
        branches = await repo.get_all_branches(filters=filters)
        
        all_branches = await repo.get_all_branches()
        countries_list = sorted(list({b.country for b in all_branches if b.country}))
        currencies_list = sorted(list({b.currency_code for b in all_branches if b.currency_code}))
        
        branch_types = request.module.app.get_branch_types()
        
        from base.repositories.setting_repository import SettingRepository
        setting_repo = SettingRepository(request.module)
        org_branch_id = await setting_repo.get_setting("org_branch_id")
        
        content = Component(module_name="base", name="admin_branches", context={
            "branches": branches, 
            "branch_types": branch_types,
            "countries_list": countries_list,
            "currencies_list": currencies_list,
            "active_search": search,
            "active_type": b_type,
            "active_status": status,
            "active_country": country,
            "active_currency": currency,
            "org_branch_id": org_branch_id
        })
        page = Page("Gestion des agences", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_add_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        contact_repo = ContactRepository(request.module)
        
        if request.method == "POST":
            form = request.form
            user_raw = request.get_session("user_payload")
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            
            branch_types = request.module.app.get_branch_types()
            selected_types = [t.slug for t in branch_types if form.get(t.slug) == "on"]

            data = {
                "branch_id": str(uuid.uuid4()),
                "code": form.get("code"),
                "name": form.get("name"),
                "description": form.get("description") or None,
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
                "created_by": user.get("user_id") if user else None,
                "currency_code": form.get("currency_code") or "XAF",
                "timezone": form.get("timezone") or "Africa/Douala",
                "tax_zone_id": form.get("tax_zone_id") or None
            }
            
            await repo.create_branch(data, selected_types)
            return response.redirect("/admin/base/branches")

        all_branches = await repo.get_all_branches()
        all_contacts = await contact_repo.get_all_contacts()
        manager_contacts = [c for c in all_contacts if c.user is not None]
        branch_types = request.module.app.get_branch_types()
        
        async with repo.get_session() as session:
            from base.models import TaxZoneModel
            from base.models.currency_model import CurrencyModel
            from core.orm import select
            tz_stmt = select(TaxZoneModel).order_by(TaxZoneModel.name)
            tz_res = await session.execute(tz_stmt)
            tax_zones = list(tz_res.scalars().all())
            
            cur_stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            cur_res = await session.execute(cur_stmt)
            all_currencies = list(cur_res.scalars().all())
            
        from core.utils import load_countries, load_timezones
        tzs_dict = load_timezones()
        all_timezones = sorted(list({tz for tzs in tzs_dict.values() for tz in tzs}))

        from base.repositories.setting_repository import SettingRepository
        from base.repositories.geo_repository import GeoRepository
        setting_repo = SettingRepository(request.module)
        geo_repo = GeoRepository(request.module)
        org_branch_id = await setting_repo.get_setting("org_branch_id")
        
        # Données de géographie normalisées
        db_countries = await geo_repo.get_all_countries()

        content = Component(module_name="base", name="admin_edit_branch", context={
            "branch": None, 
            "branches": all_branches, 
            "contacts": manager_contacts, 
            "branch_types": branch_types, 
            "currencies": all_currencies, 
            "timezones": all_timezones,
            "countries": db_countries, # Remplacé par les pays de notre DB
            "tax_zones": tax_zones,
            "org_branch_id": org_branch_id
        })
        page = Page("Ajouter une agence", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_add_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        contact_repo = ContactRepository(request.module)
        
        if request.method == "POST":
            form = request.form
            user_raw = request.get_session("user_payload")
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            
            branch_types = request.module.app.get_branch_types()
            selected_types = [t.slug for t in branch_types if form.get(t.slug) == "on"]

            # Validation de la géographie stricte
            city_id_raw = form.get("city_id")
            if not city_id_raw:
                return await response.render_page(Page("Erreur de validation", Component("base", "404_admin", {"error": "La ville est requise pour créer une agence."})))
            
            from base.repositories.geo_repository import GeoRepository
            geo_repo = GeoRepository(request.module)
            city_obj = await geo_repo.get_city_by_id(int(city_id_raw))
            if not city_obj:
                return await response.render_page(Page("Erreur de validation", Component("base", "404_admin", {"error": "La ville sélectionnée est introuvable."})))
            
            # Récupération automatique du pays et de sa devise
            region_obj = city_obj.region
            country_obj = region_obj.country
            
            currency_code = country_obj.default_currency_code or form.get("currency_code") or "XAF"

            data = {
                "branch_id": str(uuid.uuid4()),
                "code": form.get("code"),
                "name": form.get("name"),
                "description": form.get("description") or None,
                "parent_branch_id": form.get("parent_branch_id") or None,
                "manager_contact_id": form.get("manager_contact_id") or None,
                "email": form.get("email") or None,
                "phone": form.get("phone") or None,
                "country": country_obj.name,
                "state": region_obj.name,
                "city": city_obj.name,
                "city_id": city_obj.id,
                "zip_code": form.get("zip_code") or city_obj.postal_code or None,
                "street": form.get("street") or None,
                "street2": form.get("street2") or None,
                "latitude": float(form.get("latitude")) if form.get("latitude") else None,
                "longitude": float(form.get("longitude")) if form.get("longitude") else None,
                "is_active": form.get("is_active") != "off",
                "created_by": user.get("user_id") if user else None,
                "currency_code": currency_code,
                "timezone": form.get("timezone") or "Africa/Douala",
                "tax_zone_id": form.get("tax_zone_id") or None
            }
            
            await repo.create_branch(data, selected_types)
            return response.redirect("/admin/base/branches")

        # GET Request logic
        all_branches = await repo.get_all_branches()
        all_contacts = await contact_repo.get_all_contacts()
        manager_contacts = [c for c in all_contacts if c.user is not None]
        branch_types = request.module.app.get_branch_types()
        
        async with repo.get_session() as session:
            from base.models import TaxZoneModel
            from base.models.currency_model import CurrencyModel
            from core.orm import select
            tz_stmt = select(TaxZoneModel).order_by(TaxZoneModel.name)
            tz_res = await session.execute(tz_stmt)
            tax_zones = list(tz_res.scalars().all())
            
            cur_stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            cur_res = await session.execute(cur_stmt)
            all_currencies = list(cur_res.scalars().all())
            
        from core.utils import load_countries, load_timezones
        tzs_dict = load_timezones()
        all_timezones = sorted(list({tz for tzs in tzs_dict.values() for tz in tzs}))

        from base.repositories.setting_repository import SettingRepository
        from base.repositories.geo_repository import GeoRepository
        setting_repo = SettingRepository(request.module)
        geo_repo = GeoRepository(request.module)
        org_branch_id = await setting_repo.get_setting("org_branch_id")
        
        db_countries = await geo_repo.get_all_countries()

        content = Component(module_name="base", name="admin_edit_branch", context={
            "branch": None, 
            "branches": all_branches, 
            "contacts": manager_contacts, 
            "branch_types": branch_types, 
            "currencies": all_currencies, 
            "timezones": all_timezones,
            "countries": db_countries, 
            "tax_zones": tax_zones,
            "org_branch_id": org_branch_id
        })
        page = Page("Ajouter une agence", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_edit_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        contact_repo = ContactRepository(request.module)
        branch_id = request.query.get("branch_id") or request.form.get("branch_id")
        branch = await repo.get_branch_by_id(branch_id)
        
        if not branch:
            return await response.abort(404, "Agence non trouvée")
        if request.method == "POST":
            form = request.form
            
            branch_types = request.module.app.get_branch_types()
            selected_types = [t.slug for t in branch_types if form.get(t.slug) == "on"]

            from base.repositories.setting_repository import SettingRepository
            setting_repo = SettingRepository(request.module)
            org_branch_id = await setting_repo.get_setting("org_branch_id")
            
            is_active_val = form.get("is_active") != "off"
            if branch_id == org_branch_id:
                is_active_val = True

            # EMPLACEMENT FIGÉ : Ne pas modifier country, state, city, city_id
            data = {
                "code": form.get("code"),
                "name": form.get("name"),
                "description": form.get("description") or None,
                "parent_branch_id": form.get("parent_branch_id") or None,
                "manager_contact_id": form.get("manager_contact_id") or None,
                "email": form.get("email") or None,
                "phone": form.get("phone") or None,
                "zip_code": form.get("zip_code") or None,
                "street": form.get("street") or None,
                "street2": form.get("street2") or None,
                "latitude": float(form.get("latitude")) if form.get("latitude") else None,
                "longitude": float(form.get("longitude")) if form.get("longitude") else None,
                "is_active": is_active_val,
                "currency_code": form.get("currency_code") or branch.currency_code or "XAF",
                "timezone": form.get("timezone") or "Africa/Douala",
                "tax_zone_id": form.get("tax_zone_id") or None
            }
            
            await repo.update_branch(branch_id, data, selected_types)
            return response.redirect("/admin/base/branches")

        all_branches = await repo.get_all_branches()
        all_contacts = await contact_repo.get_all_contacts()
        manager_contacts = [c for c in all_contacts if c.user is not None]
        branch_types = request.module.app.get_branch_types()
        
        async with repo.get_session() as session:
            from base.models import TaxZoneModel
            from base.models.currency_model import CurrencyModel
            from core.orm import select
            tz_stmt = select(TaxZoneModel).order_by(TaxZoneModel.name)
            tz_res = await session.execute(tz_stmt)
            tax_zones = list(tz_res.scalars().all())
            
            cur_stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            cur_res = await session.execute(cur_stmt)
            all_currencies = list(cur_res.scalars().all())
            
        from core.utils import load_countries, load_timezones
        tzs_dict = load_timezones()
        all_timezones = sorted(list({tz for tzs in tzs_dict.values() for tz in tzs}))

        from base.repositories.setting_repository import SettingRepository
        setting_repo = SettingRepository(request.module)
        org_branch_id = await setting_repo.get_setting("org_branch_id")

        content = Component(module_name="base", name="admin_edit_branch", context={
            "branch": branch, 
            "branches": all_branches, 
            "contacts": manager_contacts, 
            "branch_types": branch_types, 
            "currencies": all_currencies, 
            "timezones": all_timezones,
            "countries": load_countries(), 
            "tax_zones": tax_zones,
            "org_branch_id": org_branch_id
        })
        page = Page("Modifier l'agence", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_delete_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        branch_id = request.query.get("branch_id") or request.form.get("branch_id")
        branch = await repo.get_branch_by_id(branch_id)
        
        from base.repositories.setting_repository import SettingRepository
        setting_repo = SettingRepository(request.module)
        org_branch_id = await setting_repo.get_setting("org_branch_id")
        
        if branch_id == org_branch_id:
            return response.redirect("/admin/base/branches")
            
        if branch and not branch.is_active:
            await repo.delete_branch(branch_id)
        return response.redirect("/admin/base/branches")

    @staticmethod
    async def admin_switch_branch(request: Request, response: Response):
        form = request.form
        branch_id = form.get("branch_id")
        
        user_raw = request.get_session("user_payload")
        user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
        
        if user:
            user_branches = user.get("branches", [])
            is_authorized = user.get("is_sudo") or any(b.get("id") == branch_id for b in user_branches)
            
            if branch_id == "all" and user.get("is_sudo"):
                user["active_branch"] = "all"
                response.set_session("user_payload", json.dumps(user))
            elif is_authorized:
                user["active_branch"] = branch_id
                response.set_session("user_payload", json.dumps(user))
                
        referrer = request.headers.get("Referer", "/admin")
        return response.redirect(referrer)

    @staticmethod
    @require_permission("base.branches:read")
    async def admin_view_branch(request: Request, response: Response):
        from base.repositories.role_repository import RoleRepository
        from base.repositories.contact_repository import ContactRepository
        
        repo = BranchRepository(request.module)
        role_repo = RoleRepository(request.module)
        contact_repo = ContactRepository(request.module)
        
        branch_id = request.query.get("branch_id")
        branch = await repo.get_branch_by_id(branch_id)
        if not branch:
            return await response.abort(404, "Agence non trouvée")
            
        users = await repo.get_branch_users(branch_id)
        
        user_roles_map = {}
        for u in users:
            u_role_ids = await role_repo.get_user_roles(u.user_id)
            all_roles = await role_repo.get_all_roles()
            user_roles_map[u.user_id] = [r for r in all_roles if r.role_id in u_role_ids]
            
        branch_types = request.module.app.get_branch_types()
        
        manager = None
        if branch.manager_contact_id:
            manager = await contact_repo.get_contact_by_id(branch.manager_contact_id)
            
        content = Component(module_name="base", name="admin_view_branch", context={
            "branch": branch,
            "users": users,
            "user_roles_map": user_roles_map,
            "branch_types": branch_types,
            "manager": manager
        })
        page = Page("Détails de l'agence", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_remove_branch_user(request: Request, response: Response):
        from base.repositories.branch_repository import BranchRepository
        from base.repositories.user_repository import UserRepository
        from base.models.branch_model import UserBranchModel
        from sqlalchemy import delete as sqla_delete
        
        repo = BranchRepository(request.module)
        user_repo = UserRepository(request.module)
        
        form = request.form
        branch_id = form.get("branch_id")
        user_id = form.get("user_id")
        
        user_obj = await user_repo.get_user_by_id(user_id)
        if user_obj and not user_obj.is_sudo:
            async with repo.get_session() as session:
                stmt = sqla_delete(UserBranchModel).where(
                    UserBranchModel.user_id == user_id,
                    UserBranchModel.branch_id == branch_id
                )
                await session.execute(stmt)
                await session.commit()
                
        return response.redirect(f"/admin/base/branches/view?branch_id={branch_id}")

    @staticmethod
    @require_permission("base.branches:write")
    async def admin_toggle_branch(request: Request, response: Response):
        repo = BranchRepository(request.module)
        form = request.form
        branch_id = form.get("branch_id")
        
        from base.repositories.setting_repository import SettingRepository
        setting_repo = SettingRepository(request.module)
        org_branch_id = await setting_repo.get_setting("org_branch_id")
        
        if branch_id == org_branch_id:
            return response.redirect("/admin/base/branches")
            
        branch = await repo.get_branch_by_id(branch_id)
        if branch:
            data = {"is_active": not branch.is_active}
            await repo.update_branch(branch_id, data)
        return response.redirect("/admin/base/branches")
