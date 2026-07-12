import uuid
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.tax_repository import TaxRepository
from core.utils import load_countries
from core.page_builder import Page, Component
from base.components import admin_layout

class TaxesWebController:
    @staticmethod
    @require_permission("base.settings:write")
    async def admin_taxes(request: Request, response: Response):
        repo = TaxRepository(request.module)
        zones = await repo.get_all_tax_zones()
        taxes = await repo.get_all_taxes()
        rules = await repo.get_all_tax_rules()
        active_tab = request.query.get("tab") or "zones"
        error = request.query.get("error")
        success = request.query.get("success")
        
        content = Component(module_name="base", name="admin_taxes", context={
            "zones": zones,
            "taxes": taxes,
            "rules": rules,
            "countries": load_countries(),
            "active_tab": active_tab,
            "error": error,
            "success": success
        })
        page = Page("Paramètres des taxes", admin_layout(content))
        return await response.render_page(page)

    # --- Tax Zones ---
    @staticmethod
    @require_permission("base.settings:write")
    async def admin_save_tax_zone(request: Request, response: Response):
        repo = TaxRepository(request.module)
        form = await request.form
        zone_id = form.get("tax_zone_id")
        
        data = {
            "name": form.get("name"),
            "code": form.get("code"),
            "country_code": form.get("country_code"),
            "description": form.get("description") or None,
            "invoice_immutable_on_validation": form.get("invoice_immutable_on_validation") == "on",
            "cash_rounding": form.get("cash_rounding") == "on",
            "legal_mentions": form.get("legal_mentions") or None,
            "is_active": form.get("is_active") == "on"
        }
        
        try:
            if zone_id:
                await repo.update_tax_zone(zone_id, data)
            else:
                data["tax_zone_id"] = str(uuid.uuid4())
                await repo.create_tax_zone(data)
        except Exception as e:
            return response.redirect(f"/admin/base/settings/taxes?tab=zones&error={str(e)}")
            
        return response.redirect("/admin/base/settings/taxes?tab=zones&success=Zone+enregistree")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_delete_tax_zone(request: Request, response: Response):
        repo = TaxRepository(request.module)
        form = await request.form
        zone_id = form.get("tax_zone_id")
        if zone_id:
            try:
                await repo.delete_tax_zone(zone_id)
            except Exception as e:
                return response.redirect(f"/admin/base/settings/taxes?tab=zones&error={str(e)}")
        return response.redirect("/admin/base/settings/taxes?tab=zones&success=Zone+supprimee")

    # --- Taxes ---
    @staticmethod
    @require_permission("base.settings:write")
    async def admin_save_tax(request: Request, response: Response):
        repo = TaxRepository(request.module)
        form = await request.form
        tax_id = form.get("tax_id")
        
        from decimal import Decimal
        data = {
            "name": form.get("name"),
            "code": form.get("code"),
            "rate": Decimal(form.get("rate") or 0),
            "account_id": form.get("account_id") or None,
            "is_active": form.get("is_active") == "on"
        }
        
        try:
            if tax_id:
                await repo.update_tax(tax_id, data)
            else:
                data["tax_id"] = str(uuid.uuid4())
                await repo.create_tax(data)
        except Exception as e:
            return response.redirect(f"/admin/base/settings/taxes?tab=taxes&error={str(e)}")
            
        return response.redirect("/admin/base/settings/taxes?tab=taxes&success=Taxe+enregistree")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_delete_tax(request: Request, response: Response):
        repo = TaxRepository(request.module)
        form = await request.form
        tax_id = form.get("tax_id")
        if tax_id:
            try:
                await repo.delete_tax(tax_id)
            except Exception as e:
                return response.redirect(f"/admin/base/settings/taxes?tab=taxes&error={str(e)}")
        return response.redirect("/admin/base/settings/taxes?tab=taxes&success=Taxe+supprimee")

    # --- Tax Rules ---
    @staticmethod
    @require_permission("base.settings:write")
    async def admin_save_tax_rule(request: Request, response: Response):
        repo = TaxRepository(request.module)
        form = await request.form
        rule_id = form.get("tax_rule_id")
        
        data = {
            "tax_zone_id": form.get("tax_zone_id"),
            "tax_id": form.get("tax_id"),
            "product_tax_category": form.get("product_tax_category") or "STANDARD"
        }
        
        try:
            if rule_id:
                await repo.update_tax_rule(rule_id, data)
            else:
                data["tax_rule_id"] = str(uuid.uuid4())
                await repo.create_tax_rule(data)
        except Exception as e:
            return response.redirect(f"/admin/base/settings/taxes?tab=rules&error={str(e)}")
            
        return response.redirect("/admin/base/settings/taxes?tab=rules&success=Regle+enregistree")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_delete_tax_rule(request: Request, response: Response):
        repo = TaxRepository(request.module)
        form = await request.form
        rule_id = form.get("tax_rule_id")
        if rule_id:
            try:
                await repo.delete_tax_rule(rule_id)
            except Exception as e:
                return response.redirect(f"/admin/base/settings/taxes?tab=rules&error={str(e)}")
        return response.redirect("/admin/base/settings/taxes?tab=rules&success=Regle+supprimee")
