from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.contact_repository import ContactRepository
import uuid

from core.page_builder import Page, Component
from base.components import admin_layout

class ContactsWebController:
    @staticmethod
    @require_permission("base.contacts:read")
    async def admin_contacts(request: Request, response: Response):
        repo = ContactRepository(request.module)
        contacts = await repo.get_all_contacts()
        
        companies_list = [c for c in contacts if c.type == "company"]
        
        contact_type = request.query.get("type")
        if contact_type:
            contacts = [c for c in contacts if c.type == contact_type]
            
        role_filter = request.query.get("role")
        if role_filter:
            legacy_map = {"customer": "client", "supplier": "fournisseur"}
            filter_slug = legacy_map.get(role_filter, role_filter)
            contacts = [c for c in contacts if filter_slug in c.roles_list]
            
        search_query = request.query.get("search")
        if search_query:
            search_query = search_query.lower()
            contacts = [c for c in contacts if search_query in c.name.lower() or (c.email and search_query in c.email.lower())]

        company_filter = request.query.get("company")
        if company_filter:
            contacts = [c for c in contacts if company_filter in [comp.contact_id for comp in c.companies]]

        all_categories = request.module.app.get_contact_categories()
        content = Component(module_name="base", name="admin_contacts", context={
            "contacts": contacts, 
            "active_type": contact_type, 
            "active_role": role_filter, 
            "search_query": search_query, 
            "categories": all_categories,
            "companies": companies_list,
            "active_company": company_filter
        })
        page = Page("Gestion des contacts", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.contacts:write")
    async def admin_add_contact(request: Request, response: Response):
        repo = ContactRepository(request.module)
        if request.method == "POST":
            form = await request.form
            
            name = form.get("name")
            c_type = form.get("type", "person")
            
            user_raw = request.get_session("user_payload")
            import json
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            
            all_categories = request.module.app.get_contact_categories()
            selected_roles = [r.slug for r in all_categories if form.get(r.slug) == "on"]
            roles_str = ",".join(selected_roles)
            
            is_customer = "client" in selected_roles
            is_supplier = "fournisseur" in selected_roles
            is_employee = "employee" in selected_roles
            is_user = "user" in selected_roles

            addresses = []
            for i in range(3):
                addr_type = form.get(f"address_type_{i}")
                if addr_type:
                    addresses.append({
                        "address_id": str(uuid.uuid4()),
                        "type": addr_type,
                        "street": form.get(f"address_street_{i}") or None,
                        "street2": form.get(f"address_street2_{i}") or None,
                        "city": form.get(f"address_city_{i}") or None,
                        "zip_code": form.get(f"address_zip_{i}") or None,
                        "state": form.get(f"address_state_{i}") or None,
                        "country": form.get(f"address_country_{i}") or None,
                        "is_default": form.get(f"address_default_{i}") == "on"
                    })

            channels = []
            for i in range(3):
                chan_type = form.get(f"channel_type_{i}")
                chan_value = form.get(f"channel_value_{i}")
                if chan_type and chan_value:
                    channels.append({
                        "channel_id": str(uuid.uuid4()),
                        "type": chan_type,
                        "value": chan_value,
                        "is_primary": form.get(f"channel_primary_{i}") == "on"
                    })

            data = {
                "contact_id": str(uuid.uuid4()),
                "type": c_type,
                "company_ids": form.getlist("company_ids"),
                "name": name,
                "display_name": name,
                "job_title": form.get("job_title") or None,
                "email": form.get("email") or None,
                "phone": form.get("phone") or None,
                "mobile": form.get("mobile") or None,
                "website": form.get("website") or None,
                "is_customer": is_customer,
                "is_supplier": is_supplier,
                "is_employee": is_employee,
                "is_user": is_user,
                "roles": roles_str,
                "notes": form.get("notes") or None,
                "created_by": user.get("user_id") if user else None,
                "addresses": addresses,
                "channels": channels
            }
            
            await repo.create_contact(data)
            return response.redirect("/admin/base/contacts")

        from core.utils import load_countries
        all_contacts = await repo.get_all_contacts()
        companies = [c for c in all_contacts if c.type == "company"]
        all_categories = request.module.app.get_contact_categories()
        
        content = Component(module_name="base", name="admin_edit_contact", context={
            "contact": None, "companies": companies, "categories": all_categories, "countries": load_countries()
        })
        page = Page("Ajouter un contact", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.contacts:write")
    async def admin_edit_contact(request: Request, response: Response):
        repo = ContactRepository(request.module)
        contact_id = request.query.get("contact_id") or request.form.get("contact_id")
        contact = await repo.get_contact_by_id(contact_id)
        
        if not contact:
            return await response.abort(404, "Contact non trouvé")

        if request.method == "POST":
            form = await request.form
            name = form.get("name")
            
            all_categories = request.module.app.get_contact_categories()
            selected_roles = [r.slug for r in all_categories if form.get(r.slug) == "on"]
            roles_str = ",".join(selected_roles)
            
            is_customer = "client" in selected_roles
            is_supplier = "fournisseur" in selected_roles
            is_employee = "employee" in selected_roles
            is_user = "user" in selected_roles

            addresses = []
            for i in range(3):
                addr_type = form.get(f"address_type_{i}")
                if addr_type:
                    addresses.append({
                        "address_id": str(uuid.uuid4()),
                        "type": addr_type,
                        "street": form.get(f"address_street_{i}") or None,
                        "street2": form.get(f"address_street2_{i}") or None,
                        "city": form.get(f"address_city_{i}") or None,
                        "zip_code": form.get(f"address_zip_{i}") or None,
                        "state": form.get(f"address_state_{i}") or None,
                        "country": form.get(f"address_country_{i}") or None,
                        "is_default": form.get(f"address_default_{i}") == "on"
                    })

            channels = []
            for i in range(3):
                chan_type = form.get(f"channel_type_{i}")
                chan_value = form.get(f"channel_value_{i}")
                if chan_type and chan_value:
                    channels.append({
                        "channel_id": str(uuid.uuid4()),
                        "type": chan_type,
                        "value": chan_value,
                        "is_primary": form.get(f"channel_primary_{i}") == "on"
                    })

            data = {
                "type": form.get("type", "person"),
                "company_ids": form.getlist("company_ids"),
                "name": name,
                "display_name": name,
                "job_title": form.get("job_title") or None,
                "email": form.get("email") or None,
                "phone": form.get("phone") or None,
                "mobile": form.get("mobile") or None,
                "website": form.get("website") or None,
                "is_customer": is_customer,
                "is_supplier": is_supplier,
                "is_employee": is_employee,
                "is_user": is_user,
                "roles": roles_str,
                "notes": form.get("notes") or None,
                "addresses": addresses,
                "channels": channels
            }
            
            await repo.update_contact(contact_id, data)
            return response.redirect("/admin/base/contacts")

        from core.utils import load_countries
        all_contacts = await repo.get_all_contacts()
        companies = [c for c in all_contacts if c.type == "company" and c.contact_id != contact_id]
        all_categories = request.module.app.get_contact_categories()
        
        content = Component(module_name="base", name="admin_edit_contact", context={
            "contact": contact, "companies": companies, "categories": all_categories, "countries": load_countries()
        })
        page = Page("Modifier le contact", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.contacts:write")
    async def admin_delete_contact(request: Request, response: Response):
        repo = ContactRepository(request.module)
        contact_id = request.query.get("contact_id") or request.form.get("contact_id")
        contact = await repo.get_contact_by_id(contact_id)
        if not contact:
            return await response.abort(404, "Contact non trouvé")
        
        if contact.user:
            import urllib.parse
            msg = "Impossible de supprimer un contact lié à un compte utilisateur."
            return response.redirect(f"/admin/base/contacts?error={urllib.parse.quote(msg)}")
            
        await repo.delete_contact(contact_id)
        return response.redirect("/admin/base/contacts")

    @staticmethod
    @require_permission("base.contacts:read")
    async def admin_view_contact(request: Request, response: Response):
        repo = ContactRepository(request.module)
        contact_id = request.query.get("contact_id")
        contact = await repo.get_contact_by_id(contact_id)
        if not contact:
            return await response.abort(404, "Contact non trouvé")
        
        content = Component(module_name="base", name="admin_view_contact", context={"contact": contact})
        page = Page("Détails du contact", admin_layout(content))
        return await response.render_page(page)
