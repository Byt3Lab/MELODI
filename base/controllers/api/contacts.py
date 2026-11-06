from __future__ import annotations
import inspect
import json
import uuid
from typing import Any
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.contact_repository import ContactRepository


class ContactsAPIController:
    """
    API Controller for Contacts (CRUD, Search, Categories, Details).
    Exposed at /api/base/contacts.
    """

    @staticmethod
    def _safe_val(val):
        if val is None or hasattr(val, "_mock_return_value"):
            return None
        return val

    @staticmethod
    def _serialize_contact(c: Any, full: bool = False) -> dict[str, Any]:
        roles = getattr(c, "roles_list", [])
        cats = [
            {
                "slug": cat.slug,
                "name": getattr(cat, "name", cat.slug),
                "color": getattr(cat, "color", "neutral"),
                "icon": getattr(cat, "icon", None)
            }
            for cat in getattr(c, "categories", [])
            if not hasattr(cat, "_mock_return_value")
        ]
        companies = [
            {"contact_id": comp.contact_id, "name": comp.name}
            for comp in getattr(c, "companies", [])
            if not hasattr(comp, "_mock_return_value")
        ]
        res = {
            "contact_id": c.contact_id,
            "name": c.name,
            "first_name": c.first_name,
            "last_name": c.last_name,
            "company_name": c.company_name,
            "job_title": ContactsAPIController._safe_val(getattr(c, "job_title", None)),
            "is_person": bool(c.is_person),
            "type": c.type,
            "email": c.email,
            "phone": c.phone,
            "mobile": ContactsAPIController._safe_val(getattr(c, "mobile", None)),
            "website": ContactsAPIController._safe_val(getattr(c, "website", None)),
            "roles": roles,
            "categories": cats,
            "companies": companies,
            "company_ids": [comp.contact_id for comp in getattr(c, "companies", []) if not hasattr(comp, "_mock_return_value")],
            "street_address": ContactsAPIController._safe_val(getattr(c, "street_address", None)),
            "country_id": ContactsAPIController._safe_val(getattr(c, "country_id", None)),
            "region_id": ContactsAPIController._safe_val(getattr(c, "region_id", None)),
            "city_id": ContactsAPIController._safe_val(getattr(c, "city_id", None)),
            "notes": ContactsAPIController._safe_val(getattr(c, "notes", None)),
            "user": {
                "user_id": str(getattr(c.user, "user_id", "")),
                "username": str(getattr(c.user, "username", "")),
                "email": getattr(c.user, "email", None)
            } if getattr(c, "user", None) and not hasattr(getattr(c, "user", None), "_mock_return_value") else None,
            "created_at": c.created_at.isoformat() if getattr(c, "created_at", None) and hasattr(c.created_at, "isoformat") else None,
            "updated_at": c.updated_at.isoformat() if getattr(c, "updated_at", None) else None,
        }
        if full:
            res["addresses"] = [
                {
                    "address_id": a.address_id,
                    "type": a.type,
                    "street": a.street,
                    "street2": a.street2,
                    "zip_code": a.zip_code,
                    "city": a.city,
                    "state": a.state,
                    "country": a.country,
                    "is_default": a.is_default,
                }
                for a in getattr(c, "addresses", [])
            ]
            res["channels"] = [
                {
                    "channel_id": ch.channel_id,
                    "type": ch.type,
                    "value": ch.value,
                    "is_primary": ch.is_primary,
                }
                for ch in getattr(c, "channels", [])
            ]
            res["employees"] = [
                {"contact_id": emp.contact_id, "name": emp.name}
                for emp in getattr(c, "employees", [])
            ]
        return res

    @staticmethod
    @require_permission("base.contacts:read")
    async def get_contacts(request: Request, response: Response):
        """
        GET /api/base/contacts
        List contacts with filtering, search and pagination.
        """
        try:
            repo = ContactRepository(request.module)
            all_contacts = await repo.get_all_contacts()

            # Filters
            c_type = request.query.get("type")
            if c_type:
                all_contacts = [c for c in all_contacts if c.type == c_type]

            role_filter = request.query.get("role")
            if role_filter:
                legacy_map = {"customer": "client", "supplier": "fournisseur"}
                filter_slug = legacy_map.get(role_filter, role_filter)
                all_contacts = [c for c in all_contacts if filter_slug in getattr(c, "roles_list", [])]

            company_filter = request.query.get("company_id") or request.query.get("company")
            if company_filter:
                all_contacts = [
                    c for c in all_contacts
                    if company_filter in [comp.contact_id for comp in getattr(c, "companies", [])]
                ]

            search_query = request.query.get("search")
            if search_query:
                q = search_query.lower()
                all_contacts = [
                    c for c in all_contacts
                    if q in c.name.lower() or (c.email and q in c.email.lower()) or (c.phone and q in c.phone.lower())
                ]

            total = len(all_contacts)
            page = max(1, int(request.query.get("page", 1)))
            limit = min(100, max(1, int(request.query.get("limit", 20))))
            offset = (page - 1) * limit

            paginated = all_contacts[offset:offset + limit]
            serialized = [ContactsAPIController._serialize_contact(c, full=False) for c in paginated]

            return response.send_json({
                "success": True,
                "data": serialized,
                "total": total,
                "page": page,
                "limit": limit
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.contacts:read")
    async def get_contact_detail(request: Request, response: Response):
        """
        GET /api/base/contacts/detail?id=<contact_id>
        """
        contact_id = request.query.get("id") or request.query.get("contact_id")
        if not contact_id:
            return response.send_json({"success": False, "error": "Identifiant de contact manquant."}, status=400)

        repo = ContactRepository(request.module)
        c = await repo.get_contact_by_id(contact_id)
        if not c:
            return response.send_json({"success": False, "error": "Contact introuvable."}, status=404)

        return response.send_json({
            "success": True,
            "data": ContactsAPIController._serialize_contact(c, full=True)
        })

    @staticmethod
    @require_permission("base.contacts:read")
    async def get_categories(request: Request, response: Response):
        """
        GET /api/base/contacts/categories
        """
        try:
            cats = request.module.app.get_contact_categories()
            data = [
                {
                    "slug": c.slug,
                    "name": getattr(c, "name", c.slug),
                    "color": getattr(c, "color", "neutral"),
                    "icon": getattr(c, "icon", None)
                }
                for c in cats
            ]
            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []})

    @staticmethod
    @require_permission("base.contacts:read")
    async def get_form_options(request: Request, response: Response):
        """
        GET /api/base/contacts/options
        Returns categories, companies list, countries, address types and channel types.
        """
        try:
            repo = ContactRepository(request.module)
            all_contacts = await repo.get_all_contacts()
            companies = [
                {"contact_id": c.contact_id, "name": c.name}
                for c in all_contacts if not c.is_person
            ]
            cats = request.module.app.get_contact_categories()
            categories = [
                {
                    "slug": c.slug,
                    "name": getattr(c, "name", c.slug),
                    "color": getattr(c, "color", "neutral"),
                    "icon": getattr(c, "icon", None)
                }
                for c in cats
            ]
            from core.utils import load_countries
            countries = load_countries()

            return response.send_json({
                "success": True,
                "data": {
                    "categories": categories,
                    "companies": companies,
                    "countries": countries,
                    "address_types": [
                        {"value": "office", "label": "Bureau (Office)"},
                        {"value": "invoice", "label": "Facturation (Invoice)"},
                        {"value": "delivery", "label": "Livraison (Delivery)"},
                        {"value": "other", "label": "Autre"}
                    ],
                    "channel_types": [
                        {"value": "email", "label": "Email secondaire"},
                        {"value": "phone", "label": "Téléphone secondaire"},
                        {"value": "whatsapp", "label": "WhatsApp"},
                        {"value": "skype", "label": "Skype"},
                        {"value": "linkedin", "label": "LinkedIn"},
                        {"value": "other", "label": "Autre"}
                    ]
                }
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": {}}, status=500)

    @staticmethod
    async def _get_payload(request: Request) -> dict:
        data = getattr(request, "json", None)
        if not data and hasattr(request, "get_json") and callable(request.get_json):
            res = request.get_json()
            data = await res if inspect.isawaitable(res) else res
        if not data and hasattr(request, "form") and request.form:
            data = dict(request.form)
        return data or {}

    @staticmethod
    @require_permission("base.contacts:write")
    async def create_contact(request: Request, response: Response):
        """
        POST /api/base/contacts
        """
        try:
            payload = await ContactsAPIController._get_payload(request)

            if not payload.get("name") and not (payload.get("first_name") or payload.get("company_name")):
                return response.send_json({"success": False, "error": "Le nom du contact est obligatoire."}, status=400)

            repo = ContactRepository(request.module)
            contact_id = str(uuid.uuid4())
            payload["contact_id"] = contact_id

            user_raw = request.get_session("user_payload")
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            if user and not payload.get("created_by"):
                payload["created_by"] = user.get("user_id")

            # Roles processing
            if "roles" in payload and isinstance(payload["roles"], list):
                payload["roles"] = ",".join(payload["roles"])

            c = await repo.create_contact(payload)
            if not c:
                return response.send_json({"success": False, "error": "Échec de création du contact."}, status=500)

            # Publish event
            if hasattr(request.module.app, "event_bus") and request.module.app.event_bus:
                await request.module.app.event_bus.publish("base", "contact.created", {"contact_id": contact_id})

            created = await repo.get_contact_by_id(contact_id)
            return response.send_json({
                "success": True,
                "message": "Contact créé avec succès.",
                "data": ContactsAPIController._serialize_contact(created, full=True)
            }, status=201)
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.contacts:write")
    async def update_contact(request: Request, response: Response):
        """
        PUT /api/base/contacts?id=<contact_id>
        """
        try:
            contact_id = request.query.get("id") or request.query.get("contact_id")
            payload = await ContactsAPIController._get_payload(request)

            if not contact_id:
                contact_id = payload.get("contact_id")

            if not contact_id:
                return response.send_json({"success": False, "error": "Identifiant manquant."}, status=400)

            user_raw = request.get_session("user_payload")
            user = json.loads(user_raw) if isinstance(user_raw, str) else user_raw
            if user and not payload.get("updated_by"):
                payload["updated_by"] = user.get("user_id")

            if "roles" in payload and isinstance(payload["roles"], list):
                payload["roles"] = ",".join(payload["roles"])

            repo = ContactRepository(request.module)
            updated = await repo.update_contact(contact_id, payload)
            if not updated:
                return response.send_json({"success": False, "error": "Contact introuvable ou échec de mise à jour."}, status=404)

            # Publish event
            if hasattr(request.module.app, "event_bus") and request.module.app.event_bus:
                await request.module.app.event_bus.publish("base", "contact.updated", {"contact_id": contact_id})

            c = await repo.get_contact_by_id(contact_id)
            return response.send_json({
                "success": True,
                "message": "Contact mis à jour avec succès.",
                "data": ContactsAPIController._serialize_contact(c, full=True)
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.contacts:delete")
    async def delete_contact(request: Request, response: Response):
        """
        DELETE /api/base/contacts?id=<contact_id>
        Orchestrates mandatory contact.before_delete Filter Hook with active DB session per AGENTS.md §3.1!
        """
        try:
            contact_id = request.query.get("id") or request.query.get("contact_id")
            if not contact_id:
                return response.send_json({"success": False, "error": "Identifiant manquant."}, status=400)

            repo = ContactRepository(request.module)

            async with repo.get_session() as session:
                c = await repo.get_contact_by_id(contact_id)
                if not c:
                    return response.send_json({"success": False, "error": "Contact introuvable."}, status=404)

                filter_payload = {
                    "entity": c,
                    "entity_id": contact_id,
                    "session": session,
                    "allowed": True,
                    "reason": None
                }

                # Mandatory deletion filter hook
                res_filter = await request.module.execute_filter("contact.before_delete", filter_payload)
                if not res_filter.get("allowed", True):
                    return response.send_json({
                        "success": False,
                        "error": res_filter.get("reason", "La suppression a été refusée par une règle de dépendance.")
                    }, status=400)

                await repo.delete_contact(contact_id)

            if hasattr(request.module.app, "event_bus") and request.module.app.event_bus:
                await request.module.app.event_bus.publish("base", "contact.deleted", {"contact_id": contact_id})

            return response.send_json({
                "success": True,
                "message": f"Contact {contact_id} supprimé avec succès."
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)
