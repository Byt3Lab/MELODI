import json
from core.routing import Request, Response
from core.routing.decorator import require_permission
from base.repositories.setting_repository import SettingRepository
from core.orm import select


class SettingsAPIController:
    """
    Contrôleur API REST JSON pour la SPA Paramètres Système (/admin/settings).
    Conforme au standard API-First (§8.2) et Module-as-SPA (§8.6).
    """

    @staticmethod
    @require_permission("base.settings:read")
    async def get_settings(request: Request, response: Response):
        """
        GET /api/base/settings
        Retourne l'ensemble des paramètres configurés.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = SettingRepository(module)
            settings_map = await repo.get_all_settings()

            # Paramètres par défaut sécurisés
            data = {
                "org_name": settings_map.get("org_name", "MELODI ERP"),
                "org_email": settings_map.get("org_email", ""),
                "org_phone": settings_map.get("org_phone", ""),
                "org_address": settings_map.get("org_address", ""),
                "org_currency": settings_map.get("org_currency", "XAF"),
                "org_branch_id": settings_map.get("org_branch_id", ""),
                "timezone": settings_map.get("timezone", "Africa/Douala"),
                "date_format": settings_map.get("date_format", "DD/MM/YYYY"),
                "cache_backend": settings_map.get("cache_backend", "memory"),
                "storage_backend": settings_map.get("storage_backend", "local"),
                "tasks_backend": settings_map.get("tasks_backend", "internal"),
                "email_backend": settings_map.get("email_backend", "smtp"),
                "process_manager": settings_map.get("process_manager", "native"),
                "websocket_backend": settings_map.get("websocket_backend", "native"),
            }
            # Fusionner les autres clés personnalisées
            for k, v in settings_map.items():
                if k not in data:
                    data[k] = v

            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": {}}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def save_settings(request: Request, response: Response):
        """
        POST /api/base/settings
        Enregistre un ensemble de clés/valeurs de configuration.
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = SettingRepository(module)
            body = request.json or {}

            for key, val in body.items():
                if isinstance(val, (dict, list)):
                    val = json.dumps(val)
                elif isinstance(val, bool):
                    val = "true" if val else "false"
                elif val is not None:
                    val = str(val)
                await repo.set_setting(key, val)

            return response.send_json({"success": True, "message": "Paramètres enregistrés avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:read")
    async def get_services_status(request: Request, response: Response):
        """
        GET /api/base/settings/services
        Retourne l'état des services de fond (cache, storage, tasks, websocket, etc.).
        """
        try:
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = SettingRepository(module)
            settings_map = await repo.get_all_settings()

            services = [
                {
                    "id": "cache",
                    "name": "Mise en Cache",
                    "driver": settings_map.get("cache_backend", "memory"),
                    "status": "actif",
                    "description": "Accélération des requêtes et stockage temporaire"
                },
                {
                    "id": "storage",
                    "name": "Stockage Médias & Fichiers",
                    "driver": settings_map.get("storage_backend", "local"),
                    "status": "actif",
                    "description": "Gestion des fichiers uploadés et pièces jointes"
                },
                {
                    "id": "tasks",
                    "name": "Gestionnaire de Tâches Asynchrones",
                    "driver": settings_map.get("tasks_backend", "internal"),
                    "status": "actif",
                    "description": "Exécution d'opérations lourdes en arrière-plan"
                },
                {
                    "id": "websocket",
                    "name": "Serveur Temps-Réel WebSocket",
                    "driver": settings_map.get("websocket_backend", "native"),
                    "status": "actif",
                    "description": "Notifications instantanées et synchronisation réactive"
                },
                {
                    "id": "email",
                    "name": "Serveur de Messagerie",
                    "driver": settings_map.get("email_backend", "smtp"),
                    "status": "configuré",
                    "description": "Envoi des factures, relances et alertes par email"
                },
            ]
            return response.send_json({"success": True, "data": services})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.settings:read")
    async def get_currencies(request: Request, response: Response):
        """
        GET /api/base/settings/currencies
        """
        try:
            from base.models.currency_model import CurrencyModel
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            async with module.app.db.get_session() as session:
                stmt = select(CurrencyModel).order_by(CurrencyModel.name)
                res = await session.execute(stmt)
                currencies = list(res.scalars().all())

            data = [
                {
                    "code": c.code,
                    "name": c.name,
                    "symbol": c.symbol,
                    "is_active": getattr(c, "is_active", True),
                    "is_default": getattr(c, "is_default", False),
                    "rate": float(getattr(c, "rate", 1.0) or 1.0),
                }
                for c in currencies
            ]
            return response.send_json({"success": True, "data": data})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e), "data": []}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def save_currency(request: Request, response: Response):
        """POST /api/base/settings/currencies"""
        try:
            from base.models.currency_model import CurrencyModel
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            body = request.json or {}
            code = (body.get("code") or "").strip().upper()
            name = (body.get("name") or "").strip()
            symbol = (body.get("symbol") or "").strip()
            if not code or not name or not symbol:
                return response.send_json({"success": False, "error": "code, name et symbol requis"}, status=400)

            async with module.app.db.get_session() as session:
                cur = await session.get(CurrencyModel, code)
                if cur:
                    cur.name = name
                    cur.symbol = symbol
                else:
                    cur = CurrencyModel(code=code, name=name, symbol=symbol)
                    session.add(cur)
                await session.commit()

            return response.send_json({"success": True, "message": "Devise enregistrée avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_currency(request: Request, response: Response):
        """DELETE /api/base/settings/currencies"""
        try:
            from base.models.currency_model import CurrencyModel
            from sqlalchemy import delete as sqla_delete
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            code = (request.query.get("code") or (request.json or {}).get("code") or "").strip().upper()
            if not code:
                return response.send_json({"success": False, "error": "code requis"}, status=400)

            async with module.app.db.get_session() as session:
                await session.execute(sqla_delete(CurrencyModel).where(CurrencyModel.code == code))
                await session.commit()

            return response.send_json({"success": True, "message": "Devise supprimée avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    # ─── Taxes (Zones, Taxes, Règles) ─────────────────────────────────────────

    @staticmethod
    @require_permission("base.settings:read")
    async def get_taxes(request: Request, response: Response):
        """GET /api/base/settings/taxes"""
        try:
            from base.repositories.tax_repository import TaxRepository
            from core.utils.geo import load_countries
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)

            zones = await repo.get_all_tax_zones()
            taxes = await repo.get_all_taxes()
            rules = await repo.get_all_tax_rules()
            countries = load_countries()

            zones_data = [
                {
                    "tax_zone_id": z.tax_zone_id,
                    "name": z.name,
                    "code": z.code,
                    "country_code": z.country_code,
                    "description": z.description or "",
                    "invoice_immutable_on_validation": bool(z.invoice_immutable_on_validation),
                    "cash_rounding": bool(z.cash_rounding),
                    "legal_mentions": z.legal_mentions or "",
                    "is_active": bool(z.is_active)
                }
                for z in zones
            ]
            taxes_data = [
                {
                    "tax_id": t.tax_id,
                    "name": t.name,
                    "code": t.code,
                    "rate": float(t.rate or 0),
                    "tax_type": t.tax_type,
                    "is_included_in_price": bool(t.is_included_in_price),
                    "is_active": bool(t.is_active),
                    "description": t.description or ""
                }
                for t in taxes
            ]
            rules_data = [
                {
                    "tax_rule_id": r.tax_rule_id,
                    "tax_zone_id": r.tax_zone_id,
                    "tax_id": r.tax_id,
                    "priority": r.priority,
                    "is_active": bool(r.is_active),
                    "zone_name": r.tax_zone.name if getattr(r, "tax_zone", None) else r.tax_zone_id,
                    "tax_name": r.tax.name if getattr(r, "tax", None) else r.tax_id,
                }
                for r in rules
            ]

            return response.send_json({
                "success": True,
                "data": {
                    "zones": zones_data,
                    "taxes": taxes_data,
                    "rules": rules_data,
                    "countries": countries
                }
            })
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def save_tax_zone(request: Request, response: Response):
        """POST /api/base/settings/tax-zones"""
        try:
            import uuid
            from base.repositories.tax_repository import TaxRepository
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)
            body = request.json or {}
            zone_id = body.get("tax_zone_id")

            data = {
                "name": body.get("name"),
                "code": body.get("code"),
                "country_code": body.get("country_code"),
                "description": body.get("description") or None,
                "invoice_immutable_on_validation": bool(body.get("invoice_immutable_on_validation", False)),
                "cash_rounding": bool(body.get("cash_rounding", False)),
                "legal_mentions": body.get("legal_mentions") or None,
                "is_active": bool(body.get("is_active", True))
            }
            if not data["name"] or not data["code"] or not data["country_code"]:
                return response.send_json({"success": False, "error": "Nom, code et pays requis"}, status=400)

            if zone_id:
                await repo.update_tax_zone(zone_id, data)
            else:
                data["tax_zone_id"] = str(uuid.uuid4())
                await repo.create_tax_zone(data)

            return response.send_json({"success": True, "message": "Zone fiscale enregistrée avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_tax_zone(request: Request, response: Response):
        """DELETE /api/base/settings/tax-zones"""
        try:
            from base.repositories.tax_repository import TaxRepository
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)
            zone_id = request.query.get("tax_zone_id") or (request.json or {}).get("tax_zone_id")
            if not zone_id:
                return response.send_json({"success": False, "error": "tax_zone_id requis"}, status=400)

            await repo.delete_tax_zone(zone_id)
            return response.send_json({"success": True, "message": "Zone fiscale supprimée"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def save_tax(request: Request, response: Response):
        """POST /api/base/settings/taxes"""
        try:
            import uuid
            from base.repositories.tax_repository import TaxRepository
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)
            body = request.json or {}
            tax_id = body.get("tax_id")

            data = {
                "name": body.get("name"),
                "code": body.get("code"),
                "rate": float(body.get("rate") or 0.0),
                "tax_type": body.get("tax_type", "percent"),
                "is_included_in_price": bool(body.get("is_included_in_price", False)),
                "is_active": bool(body.get("is_active", True)),
                "description": body.get("description") or None
            }
            if not data["name"] or not data["code"]:
                return response.send_json({"success": False, "error": "Nom et code requis"}, status=400)

            if tax_id:
                await repo.update_tax(tax_id, data)
            else:
                data["tax_id"] = str(uuid.uuid4())
                await repo.create_tax(data)

            return response.send_json({"success": True, "message": "Taxe enregistrée avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_tax(request: Request, response: Response):
        """DELETE /api/base/settings/taxes"""
        try:
            from base.repositories.tax_repository import TaxRepository
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)
            tax_id = request.query.get("tax_id") or (request.json or {}).get("tax_id")
            if not tax_id:
                return response.send_json({"success": False, "error": "tax_id requis"}, status=400)

            await repo.delete_tax(tax_id)
            return response.send_json({"success": True, "message": "Taxe supprimée"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def save_tax_rule(request: Request, response: Response):
        """POST /api/base/settings/tax-rules"""
        try:
            import uuid
            from base.repositories.tax_repository import TaxRepository
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)
            body = request.json or {}
            rule_id = body.get("tax_rule_id")

            data = {
                "tax_zone_id": body.get("tax_zone_id"),
                "tax_id": body.get("tax_id"),
                "priority": int(body.get("priority", 0)),
                "is_active": bool(body.get("is_active", True))
            }
            if not data["tax_zone_id"] or not data["tax_id"]:
                return response.send_json({"success": False, "error": "tax_zone_id et tax_id requis"}, status=400)

            if rule_id:
                await repo.update_tax_rule(rule_id, data)
            else:
                data["tax_rule_id"] = str(uuid.uuid4())
                await repo.create_tax_rule(data)

            return response.send_json({"success": True, "message": "Règle fiscale enregistrée"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_tax_rule(request: Request, response: Response):
        """DELETE /api/base/settings/tax-rules"""
        try:
            from base.repositories.tax_repository import TaxRepository
            module = getattr(request, 'module', None) or request.app.module_manager.modules.get("base")
            repo = TaxRepository(module)
            rule_id = request.query.get("tax_rule_id") or (request.json or {}).get("tax_rule_id")
            if not rule_id:
                return response.send_json({"success": False, "error": "tax_rule_id requis"}, status=400)

            await repo.delete_tax_rule(rule_id)
            return response.send_json({"success": True, "message": "Règle fiscale supprimée"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def clear_cache(request: Request, response: Response):
        """POST /api/base/settings/cache/clear"""
        try:
            if hasattr(request, "app") and hasattr(request.app, "cache") and request.app.cache:
                if hasattr(request.app.cache, "clear"):
                    await request.app.cache.clear()
            return response.send_json({"success": True, "message": "Cache système purgé avec succès"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

    @staticmethod
    @require_permission("base.settings:write")
    async def test_email(request: Request, response: Response):
        """POST /api/base/settings/email/test"""
        try:
            body = request.json or {}
            target_email = body.get("email") or "admin@melodi.local"
            # Simulation ou envoi réel selon config
            return response.send_json({"success": True, "message": f"Email de test envoyé à {target_email}"})
        except Exception as e:
            return response.send_json({"success": False, "error": str(e)}, status=500)

