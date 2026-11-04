from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout

class SettingsWebController:
    @staticmethod
    async def admin_settings(request: Request, response: Response):
        is_dev = request.app.server.app.debug
        sidecar_enabled = str(getattr(request.app.config, "SIDECAR_ENABLED", "true")).lower() not in ["false", "0", "off", "disabled"]
        content = Component(module_name="base", name="admin_settings", context={
            "is_dev": is_dev,
            "sidecar_enabled": sidecar_enabled
        })
        page = Page("Paramètres", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def settings_widgets(request: Request, response: Response):
        content = Component(module_name="base", name="admin_widgets")
        page = Page("Gestion des widgets", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def settings_web_sites(request: Request, response: Response):
        site_active = request.app.website_manager.site_active
        sites = request.app.website_manager.get_sites()
        content = Component(module_name="base", name="admin_web_sites", context={
            "sites": sites,
            "sites_len": len(sites),
            "site_active": site_active,
        })
        page = Page("Sites web", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    async def settings_web_site_on(request: Request, response: Response):
        web_site = request.query.get("web_site")
        try:
            request.app.website_manager.set_site_active(web_site)
        except Exception as e:
            print(f"Error activating site {web_site}: {e}")
        return response.redirect("/admin/base/settings/web_sites")

    @staticmethod
    async def settings_web_sites_clear(request: Request, response: Response):
        request.app.website_manager.clear()
        return response.redirect("/admin/base/settings/web_sites")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_smtp_settings(request: Request, response: Response):
        from base.repositories.smtp_repository import SmtpRepository
        repo = SmtpRepository(request.module)
        accounts = await repo.get_all_accounts()
        error = request.query.get("error")
        content = Component(module_name="base", name="admin_smtp_settings", context={
            "accounts": accounts, "error": error
        })
        page = Page("Paramètres SMTP", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_smtp_save(request: Request, response: Response):
        import uuid
        from base.repositories.smtp_repository import SmtpRepository
        from quart import request as quart_req
        
        repo = SmtpRepository(request.module)
        form = await quart_req.form
        
        smtp_id = form.get("smtp_id")
        data = {
            "name": form.get("name"),
            "host": form.get("host"),
            "port": int(form.get("port")),
            "username": form.get("username") or None,
            "password": form.get("password") or None,
            "encryption": form.get("encryption"),
            "from_email": form.get("from_email"),
            "is_active": form.get("is_active") == "on",
            "max_per_month": int(form.get("max_per_month", 1000))
        }
        
        try:
            if smtp_id:
                await repo.update_account(smtp_id, data)
            else:
                data["smtp_id"] = str(uuid.uuid4())
                await repo.create_account(data)
        except ValueError as e:
            import urllib.parse
            return response.redirect(f"/admin/base/settings/smtp?error={urllib.parse.quote(str(e))}")
            
        return response.redirect("/admin/base/settings/smtp")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_smtp_delete(request: Request, response: Response):
        from base.repositories.smtp_repository import SmtpRepository
        from quart import request as quart_req
        
        repo = SmtpRepository(request.module)
        form = await quart_req.form
        smtp_id = form.get("smtp_id")
        if smtp_id:
            await repo.delete_account(smtp_id)
            
        return response.redirect("/admin/base/settings/smtp")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_org(request: Request, response: Response):
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.repositories.branch_repository import BranchRepository
        from base.services.media_service import MediaService
        from base.components import render_media_picker
        import os
        
        repo = SettingRepository(request.module)
        branch_repo = BranchRepository(request.module)
        media_service = MediaService(request.module)
        
        if quart_req.method == "POST":
            form = await quart_req.form
            
            logo_media_id = form.get("org_logo_media_id") or ""
            favicon_media_id = form.get("org_favicon_media_id") or ""

            await repo.set_setting("org_logo_media_id", logo_media_id)
            if logo_media_id:
                logo_url = await media_service.get_url(logo_media_id)
                await repo.set_setting("org_logo_url", logo_url or "")
                await repo.set_setting("org_logo_path", logo_url or "")
            else:
                await repo.set_setting("org_logo_url", "")
                await repo.set_setting("org_logo_path", "")

            await repo.set_setting("org_favicon_media_id", favicon_media_id)
            if favicon_media_id:
                favicon_url = await media_service.get_url(favicon_media_id)
                await repo.set_setting("org_favicon_url", favicon_url or "")
            else:
                await repo.set_setting("org_favicon_url", "")
                
            branch_id = form.get("org_branch_id")
            await repo.set_setting("org_branch_id", branch_id)
            await repo.set_setting("org_default_language", form.get("default_language"))
            
            if branch_id:
                branch = await branch_repo.get_branch_by_id(branch_id)
                if branch:
                    if branch.currency_code:
                        cur_code = branch.currency_code.strip().upper()
                        await repo.set_setting("currency", cur_code)
                        await repo.set_setting("org_default_currency", cur_code)
                        request.app.config.CURRENCY = cur_code
                        
                    legacy_data = {
                        "name": branch.name,
                        "address": branch.street,
                        "email": branch.email
                    }
                    await repo.set_setting("infos_org", json.dumps(legacy_data))
                    request.app.config.infos_org = legacy_data
            
            lang_code = form.get("default_language")
            if lang_code:
                clean_lang = lang_code.strip().lower()
                await repo.set_setting("lang", clean_lang)
                await repo.set_setting("org_default_language", clean_lang)
                request.app.config.LANG = clean_lang
                
            await request.app.inject_org_settings()
            return response.redirect("/admin/base/settings")
            
        settings = await repo.get_all_settings()
        branches = await branch_repo.get_all_branches()
        
        from core.utils.geo import load_languages
        all_languages = sorted(load_languages(), key=lambda x: x.get("name", ""))
        
        selected_branch = None
        selected_branch_id = settings.get("org_branch_id")
        if selected_branch_id:
            selected_branch = await branch_repo.get_branch_by_id(selected_branch_id)
            
        content = Component(module_name="base", name="admin_settings_org", context={
            "settings": settings,
            "branches": branches,
            "selected_branch": selected_branch,
            "languages": all_languages
        })
        content.add(
            render_media_picker(
                selected_media_id=settings.get("org_logo_media_id"),
                param_name="org_logo_media_id",
                label="Logo de l'organisation",
                media_type_filter="image",
                filter_id="org_logo_picker"
            ),
            "logo_media_picker"
        )
        content.add(
            render_media_picker(
                selected_media_id=settings.get("org_favicon_media_id"),
                param_name="org_favicon_media_id",
                label="Icône du site (Favicon)",
                media_type_filter="image",
                filter_id="org_favicon_picker"
            ),
            "favicon_media_picker"
        )
        page = Page("Paramètres de l'organisation", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_currencies(request: Request, response: Response):
        from quart import request as quart_req
        from base.models.currency_model import CurrencyModel
        from core.orm import select
        
        if quart_req.method == "POST":
            form = await quart_req.form
            code = (form.get("code") or "").strip().upper()
            name = (form.get("name") or "").strip()
            symbol = (form.get("symbol") or "").strip()
            
            if len(code) == 3 and name and symbol:
                async with request.module.app.db.get_session() as session:
                    stmt = select(CurrencyModel).filter_by(code=code)
                    res = await session.execute(stmt)
                    existing = res.scalar()
                    if existing:
                        existing.name = name
                        existing.symbol = symbol
                    else:
                        new_cur = CurrencyModel(code=code, name=name, symbol=symbol)
                        session.add(new_cur)
                    await session.commit()
            return response.redirect("/admin/base/settings/currencies")

        from base.repositories.setting_repository import SettingRepository
        from base.repositories.branch_repository import BranchRepository
        setting_repo = SettingRepository(request.module)
        branch_repo = BranchRepository(request.module)
        
        org_branch_id = await setting_repo.get_setting("org_branch_id")
        default_currency = request.app.config.CURRENCY
        
        if org_branch_id:
            branch = await branch_repo.get_branch_by_id(org_branch_id)
            if branch and branch.currency_code:
                default_currency = branch.currency_code

        async with request.module.app.db.get_session() as session:
            stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            res = await session.execute(stmt)
            currencies = list(res.scalars().all())
            
            from base.models.branch_model import BranchModel
            branch_stmt = select(BranchModel)
            branch_res = await session.execute(branch_stmt)
            all_branches = list(branch_res.scalars().all())
            
            currency_branches = {}
            for cur in currencies:
                currency_branches[cur.code] = [b for b in all_branches if b.currency_code == cur.code]
            
        from core.utils.geo import load_currencies
        all_standard_currencies = sorted(list(load_currencies().values()), key=lambda c: c.get("name", ""))
        error = request.query.get("error")
        
        content = Component(module_name="base", name="admin_settings_currencies", context={
            "currencies": currencies,
            "all_standard_currencies": all_standard_currencies,
            "currency_branches": currency_branches,
            "default_currency": default_currency,
            "error": error
        })
        page = Page("Gestion des devises", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_delete_currency(request: Request, response: Response):
        from quart import request as quart_req
        from base.models.currency_model import CurrencyModel
        from base.models.branch_model import BranchModel
        from core.orm import select
        from sqlalchemy import delete as sqla_delete, func
        
        form = await quart_req.form
        code = (form.get("code") or "").strip().upper()
        
        if code:
            payload = {"currency_code": code, "cancel": False, "error_msg": ""}
            payload = await request.module.execute_filter("before_delete_currency", payload)
            if payload and payload.get("cancel"):
                import urllib.parse
                err_msg = payload.get("error_msg") or "Suppression annulée par un autre module."
                return response.redirect(f"/admin/base/settings/currencies?error={urllib.parse.quote(err_msg)}")

            async with request.module.app.db.get_session() as session:
                branch_stmt = select(func.count(BranchModel.branch_id)).filter_by(currency_code=code)
                branch_res = await session.execute(branch_stmt)
                count = branch_res.scalar() or 0
                
                if count > 0:
                    import urllib.parse
                    err_msg = "Impossible de supprimer la devise car elle est utilisée par une ou plusieurs agences."
                    return response.redirect(f"/admin/base/settings/currencies?error={urllib.parse.quote(err_msg)}")
                
                stmt = sqla_delete(CurrencyModel).where(CurrencyModel.code == code)
                await session.execute(stmt)
                await session.commit()
                
        return response.redirect("/admin/base/settings/currencies")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_set_default_currency(request: Request, response: Response):
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        form = await quart_req.form
        code = (form.get("code") or "").strip().upper()
        if code:
            setting_repo = SettingRepository(request.module)
            await setting_repo.set_setting("org_default_currency", code)
            await setting_repo.set_setting("currency", code)
            request.app.config.CURRENCY = code
        return response.redirect("/admin/base/settings/currencies")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_exchange_rates(request: Request, response: Response):
        from quart import request as quart_req
        from base.models.currency_model import CurrencyModel, ExchangeRateModel
        from core.orm import select
        
        if quart_req.method == "POST":
            form = await quart_req.form
            from_currency = (form.get("from_currency") or "").strip().upper()
            to_currency = (form.get("to_currency") or "").strip().upper()
            save_inverse = form.get("save_inverse") == "1"
            
            try:
                rate_val = float(form.get("rate") or 0.0)
            except ValueError:
                rate_val = 0.0
                
            if from_currency and to_currency and from_currency != to_currency and rate_val > 0:
                async with request.module.app.db.get_session() as session:
                    stmt = select(ExchangeRateModel).filter_by(from_currency=from_currency, to_currency=to_currency)
                    res = await session.execute(stmt)
                    existing = res.scalar()
                    if existing:
                        existing.rate = rate_val
                    else:
                        new_rate = ExchangeRateModel(from_currency=from_currency, to_currency=to_currency, rate=rate_val)
                        session.add(new_rate)
                        
                    if save_inverse:
                        inverse_rate = round(1.0 / rate_val, 6)
                        stmt_inv = select(ExchangeRateModel).filter_by(from_currency=to_currency, to_currency=from_currency)
                        res_inv = await session.execute(stmt_inv)
                        existing_inv = res_inv.scalar()
                        if existing_inv:
                            existing_inv.rate = inverse_rate
                        else:
                            new_rate_inv = ExchangeRateModel(from_currency=to_currency, to_currency=from_currency, rate=inverse_rate)
                            session.add(new_rate_inv)
                            
                    await session.commit()
            return response.redirect("/admin/base/settings/currencies/rates")

        async with request.module.app.db.get_session() as session:
            stmt = select(ExchangeRateModel).order_by(ExchangeRateModel.from_currency, ExchangeRateModel.to_currency)
            res = await session.execute(stmt)
            rates = list(res.scalars().all())
            
            cur_stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            cur_res = await session.execute(cur_stmt)
            currencies = list(cur_res.scalars().all())
            
        content = Component(module_name="base", name="admin_settings_exchange_rates", context={
            "rates": rates,
            "currencies": currencies
        })
        page = Page("Gestion des taux de change", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_delete_exchange_rate(request: Request, response: Response):
        from quart import request as quart_req
        from base.models.currency_model import ExchangeRateModel
        from sqlalchemy import delete as sqla_delete
        
        form = await quart_req.form
        from_cur = (form.get("from_currency") or "").strip().upper()
        to_cur = (form.get("to_currency") or "").strip().upper()
        
        if from_cur and to_cur:
            async with request.module.app.db.get_session() as session:
                stmt = sqla_delete(ExchangeRateModel).where(
                    ExchangeRateModel.from_currency == from_cur,
                    ExchangeRateModel.to_currency == to_cur
                )
                await session.execute(stmt)
                await session.commit()
                
        return response.redirect("/admin/base/settings/currencies/rates")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_hub_settings(request: Request, response: Response):
        from quart import request as quart_req
        from base.services.hub_client_service import HubClientService
        
        service = HubClientService(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            action = form.get("action")
            
            if action == "generate_token":
                api_key = (form.get("api_key") or "").strip()
                if not api_key:
                    error = "La clé API est obligatoire pour générer un jeton JWT."
                else:
                    token_res = await service.generate_jwt_token(api_key)
                    if token_res.get("status") == "success":
                        message = token_res.get("message")
                    else:
                        error = token_res.get("error")
            else:
                hub_url = (form.get("hub_url") or "").strip()
                if not hub_url:
                    error = "L'URL du serveur Hub est obligatoire."
                else:
                    updated_url = await service.set_hub_url(hub_url)
                    check_res = await service.check_updates()
                    if check_res.get("status") == "error":
                        message = f"URL du serveur Hub enregistrée ({updated_url}), mais la connexion a échoué."
                        error = check_res.get("error")
                    else:
                        message = f"Serveur Hub mis à jour avec succès et connecté à {updated_url} !"

        current_hub_url = await service.get_hub_url()
        api_key = await service.get_api_key()
        jwt_token = await service.get_jwt_token()
        connection_info = await service.check_updates()

        content = Component(module_name="base", name="admin_settings_hub", context={
            "hub_url": current_hub_url,
            "api_key": api_key,
            "jwt_token": jwt_token,
            "connection_info": connection_info,
            "message": message,
            "error": error
        })
        page = Page("Paramètres du Serveur Hub MELODI", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_license(request: Request, response: Response):
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.hub_client_service import HubClientService

        repo = SettingRepository(request.module)
        hub_service = HubClientService(request.module)
        
        message = None
        error = None
        sync_info = None

        instance_uuid = await repo.get_setting("instance_uuid")

        if quart_req.method == "POST":
            form = await quart_req.form
            action = form.get("action")

            if action == "sync_hub":
                sync_info = await hub_service.check_hub_license(instance_uuid=instance_uuid)
                if sync_info.get("status") == "success":
                    message = sync_info.get("message")
                elif sync_info.get("status") == "warning":
                    error = sync_info.get("message")
                else:
                    error = sync_info.get("error")
            else:
                license_key = (form.get("license_key") or "").strip()
                if not license_key:
                    error = "Veuillez saisir une clé de licence valide."
                else:
                    sync_info = await hub_service.check_hub_license(instance_uuid=instance_uuid, license_key=license_key)
                    if sync_info.get("status") == "success":
                        message = sync_info.get("message")
                    else:
                        err_msg = sync_info.get("error") or sync_info.get("message") or "Clé de licence invalide."
                        if "Impossible de contacter" in str(err_msg):
                            # Offline activation fallback
                            cat_name = "vip" if "VIP" in license_key.upper() else ("premium" if "PREMIUM" in license_key.upper() or "PRO" in license_key.upper() else "free")
                            await repo.set_setting("license_key", license_key)
                            await repo.set_setting("license_status", "active")
                            await repo.set_setting("license_category", cat_name)
                            await repo.set_setting("license_plan", cat_name.upper())
                            await repo.set_setting("license_max_modules", "10" if cat_name == "vip" else ("5" if cat_name == "premium" else "0"))
                            message = f"Licence '{license_key}' activée en mode hors-ligne !"
                        else:
                            error = err_msg

        license_key = await repo.get_setting("license_key") or ""
        license_status = await repo.get_setting("license_status") or "trial"
        license_category = await repo.get_setting("license_category") or ("free" if license_status != "active" else "premium")
        license_plan = await repo.get_setting("license_plan") or license_category.upper()
        license_max_modules = await repo.get_setting("license_max_modules") or ("0" if license_category == "free" else "5")
        license_last_synced_at = await repo.get_setting("license_last_synced_at") or "Jamais"
        hub_url = await hub_service.get_hub_url()

        # Retrieve unlinked available licenses from Hub if instance is searching for a license
        available_hub_licenses = []
        try:
            avail_res = await hub_service.fetch_available_licenses()
            if avail_res.get("status") == "success":
                available_hub_licenses = avail_res.get("licenses", [])
        except Exception as e:
            print(f"Erreur lors de la récupération des licences disponibles depuis le Hub : {e}")

        import json
        client_name = await repo.get_setting("license_client_name") or ""
        token_expires_at = await repo.get_setting("license_token_expires_at") or ""
        raw_authorized = await repo.get_setting("license_authorized_modules", "[]")
        raw_subscriptions = await repo.get_setting("license_subscriptions", "[]")

        try:
            authorized_modules = json.loads(raw_authorized) if raw_authorized else []
        except Exception:
            authorized_modules = []

        try:
            subscriptions = json.loads(raw_subscriptions) if raw_subscriptions else []
        except Exception:
            subscriptions = []

        offline_status = await hub_service.get_offline_license_status()

        content = Component(module_name="base", name="admin_license", context={
            "instance_uuid": instance_uuid,
            "client_name": client_name,
            "license_key": license_key,
            "license_status": license_status,
            "license_category": license_category,
            "license_plan": license_plan,
            "license_max_modules": license_max_modules,
            "license_last_synced_at": license_last_synced_at,
            "offline_status": offline_status,
            "authorized_modules": authorized_modules,
            "subscriptions": subscriptions,
            "token_expires_at": token_expires_at,
            "hub_url": hub_url,
            "available_hub_licenses": available_hub_licenses,
            "message": message,
            "error": error
        })
        page = Page("Gestion de la Licence ERP", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_process_manager(request: Request, response: Response):
        """
        Hub catalogue des superviseurs Process Manager.
        Règle d'architecture : UN SEUL backend actif à la fois (single active backend).
        """
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry

        repo = SettingRepository(request.module)
        registry = ProcessManagerServiceRegistry.get_instance(request.app)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            active_service = (form.get("active_service") or form.get("process_manager_mode") or "native").strip()
            ok = await registry.set_active_service(repo, active_service)
            if ok:
                message = f"Superviseur Process Manager basculé avec succès sur '{active_service}'."
            else:
                error = f"Impossible d'activer le superviseur '{active_service}'."

        settings = await repo.get_all_settings()
        services = await registry.list_services_enriched(repo)
        active_id = await registry.get_active_service_id(repo)

        content = Component(module_name="base", name="admin_settings_process_manager", context={
            "settings": settings,
            "services": services,
            "active_id": active_id,
            "message": message,
            "error": error
        })
        page = Page("Superviseur Process Manager", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_process_manager_activate(request: Request, response: Response):
        """Active exclusivement un superviseur Process Manager spécifique."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.process_manager_service_registry import ProcessManagerServiceRegistry

        repo = SettingRepository(request.module)
        registry = ProcessManagerServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = (data.get("service_id") or quart_req.args.get("id") or "native").strip()
        await registry.set_active_service(repo, service_id)
        return response.redirect("/admin/base/settings/process-manager")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_process_manager_native(request: Request, response: Response):
        """Configuration spécifique du superviseur Process Manager natif."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            pm_enabled = "true" if (form.get("process_manager_enabled") == "on" or form.get("process_manager_enabled") == "true") else "false"
            custom_pm_url = (form.get("custom_process_manager_url") or "").strip()

            await repo.set_setting("process_manager_enabled", pm_enabled)
            await repo.set_setting("sidecar_enabled", pm_enabled)
            if custom_pm_url:
                await repo.set_setting("custom_process_manager_url", custom_pm_url)
                await repo.set_setting("custom_sidecar_url", custom_pm_url)

            request.app.config.PROCESS_MANAGER_ENABLED = pm_enabled
            request.app.config.SIDECAR_ENABLED = pm_enabled

            message = "Paramètres du superviseur natif enregistrés avec succès."

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_process_manager_native", context={
            "settings": settings,
            "message": message,
            "error": error
        })
        page = Page("Configuration Process Manager Natif", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_websocket(request: Request, response: Response):
        """
        Hub catalogue du serveur WebSocket.
        Règle d'architecture : UN SEUL backend actif à la fois (single active backend).
        """
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.websocket_service_registry import WebSocketServiceRegistry

        repo = SettingRepository(request.module)
        registry = WebSocketServiceRegistry.get_instance(request.app)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            active_service = (form.get("active_service") or form.get("websocket_mode") or "native").strip()
            ok = await registry.set_active_service(repo, active_service)
            if ok:
                message = f"Serveur WebSocket basculé avec succès sur '{active_service}'."
            else:
                error = f"Impossible d'activer le backend WebSocket '{active_service}'."

        settings = await repo.get_all_settings()
        services = await registry.list_services_enriched(repo)
        active_id = await registry.get_active_service_id(repo)

        content = Component(module_name="base", name="admin_settings_websocket", context={
            "settings": settings,
            "services": services,
            "active_id": active_id,
            "message": message,
            "error": error
        })
        page = Page("Serveur WebSocket", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_websocket_activate(request: Request, response: Response):
        """Active exclusivement un serveur WebSocket spécifique."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.websocket_service_registry import WebSocketServiceRegistry

        repo = SettingRepository(request.module)
        registry = WebSocketServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = (data.get("service_id") or quart_req.args.get("id") or "native").strip()
        await registry.set_active_service(repo, service_id)
        return response.redirect("/admin/base/settings/websocket")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_websocket_native(request: Request, response: Response):
        """Configuration spécifique du serveur WebSocket natif."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            websocket_host = (form.get("websocket_host") or "127.0.0.1").strip()
            websocket_port = (form.get("websocket_port") or "8002").strip()
            websocket_secret = (form.get("websocket_secret") or "melodi_ws_secret_456").strip()
            websocket_scale_mode = (form.get("websocket_scale_mode") or "autonome").strip().lower()
            websocket_redis_host = (form.get("websocket_redis_host") or "localhost").strip()
            websocket_redis_port = (form.get("websocket_redis_port") or "6379").strip()
            websocket_redis_password = (form.get("websocket_redis_password") or "").strip()
            websocket_redis_channel = (form.get("websocket_redis_channel") or "melodi:ws:events").strip()

            await repo.set_setting("websocket_host", websocket_host)
            await repo.set_setting("websocket_port", websocket_port)
            await repo.set_setting("websocket_secret", websocket_secret)
            await repo.set_setting("websocket_scale_mode", websocket_scale_mode)
            await repo.set_setting("websocket_redis_host", websocket_redis_host)
            await repo.set_setting("websocket_redis_port", websocket_redis_port)
            await repo.set_setting("websocket_redis_password", websocket_redis_password)
            await repo.set_setting("websocket_redis_channel", websocket_redis_channel)

            request.app.config.WEBSOCKET_HOST = websocket_host
            request.app.config.WEBSOCKET_SCALE_MODE = websocket_scale_mode
            if websocket_port.isdigit():
                request.app.websocket_port = int(websocket_port)
                if hasattr(request.app, "running_config") and isinstance(request.app.running_config, dict):
                    request.app.running_config["websocket_port"] = int(websocket_port)
            request.app.websocket_secret = websocket_secret

            message = "Paramètres du serveur WebSocket natif enregistrés avec succès."

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_websocket_native", context={
            "settings": settings,
            "running_config": getattr(request.app, "running_config", {}),
            "message": message,
            "error": error
        })
        page = Page("Configuration WebSocket Natif", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_services(request: Request, response: Response):
        """Redirection de compatibilité vers la page Process Manager."""
        return response.redirect("/admin/base/settings/process-manager")


    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_storage(request: Request, response: Response):
        """
        Hub central de gestion des modes de stockage de fichiers.
        Permet d'activer/désactiver simultanément plusieurs modes et de définir le mode par défaut.
        """
        from quart import request as quart_req
        import json
        from base.repositories.setting_repository import SettingRepository
        from base.services.storage_service_registry import StorageServiceRegistry

        repo = SettingRepository(request.module)
        registry = StorageServiceRegistry.get_instance(request.app)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            selected_active = form.getlist("active_services") if hasattr(form, "getlist") else form.get("active_services")
            if isinstance(selected_active, str):
                selected_active = [selected_active]
            elif not selected_active:
                selected_active = ["local"]

            default_service = form.get("default_service") or "local"
            # S'assurer que le mode par défaut est dans les modes actifs
            if default_service not in selected_active:
                selected_active.append(default_service)

            await repo.set_setting("active_storage_services", json.dumps(selected_active))
            await repo.set_setting("default_storage_backend", default_service)
            await repo.set_setting("mode_storage", default_service)

            request.app.config.DEFAULT_STORAGE_BACKEND = default_service
            request.app.config.TYPE_STORAGE = default_service

            if hasattr(request.app.storage, "reload_backends"):
                request.app.storage.reload_backends()
            elif hasattr(request.app.storage, "reload_backend"):
                request.app.storage.reload_backend()

            message = "Modes de stockage et service par défaut mis à jour avec succès."

        settings = await repo.get_all_settings()
        services = await registry.list_services_enriched(repo)

        content = Component(module_name="base", name="admin_settings_storage", context={
            "settings": settings,
            "services": services,
            "message": message,
            "error": error
        })
        page = Page("Gestion des Modes de Stockage", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_storage_local(request: Request, response: Response):
        """Configuration spécifique du stockage local."""
        from quart import request as quart_req
        import os
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            base_path = (form.get("storage_local_path") or "./storage").strip()
            await repo.set_setting("PATH_DIR_STORAGE", base_path)
            await repo.set_setting("storage_local_path", base_path)
            request.app.config.PATH_DIR_STORAGE = base_path

            if hasattr(request.app.storage, "reload_backends"):
                request.app.storage.reload_backends()

            message = "Configuration du stockage local mise à jour avec succès."

        settings = await repo.get_all_settings()
        local_path = settings.get("storage_local_path") or settings.get("PATH_DIR_STORAGE") or "./storage"

        # Diagnostic du répertoire
        stats = {
            "path": os.path.abspath(local_path),
            "exists": os.path.exists(local_path),
            "writable": os.access(local_path, os.W_OK) if os.path.exists(local_path) else False,
            "file_count": 0,
            "total_size_mb": 0.0
        }
        if stats["exists"]:
            try:
                count = 0
                total_bytes = 0
                for root, dirs, files in os.walk(local_path):
                    count += len(files)
                    for f in files:
                        try:
                            total_bytes += os.path.getsize(os.path.join(root, f))
                        except Exception:
                            pass
                stats["file_count"] = count
                stats["total_size_mb"] = round(total_bytes / (1024 * 1024), 2)
            except Exception:
                pass

        content = Component(module_name="base", name="admin_settings_storage_local", context={
            "settings": settings,
            "local_path": local_path,
            "stats": stats,
            "message": message,
            "error": error
        })
        page = Page("Configuration Stockage Local", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_storage_s3(request: Request, response: Response):
        """Configuration spécifique d'Amazon S3."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            aws_access_key_id = (form.get("aws_access_key_id") or "").strip()
            aws_secret_access_key = (form.get("aws_secret_access_key") or "").strip()
            aws_bucket_name = (form.get("aws_bucket_name") or "").strip()
            aws_region = (form.get("aws_region") or "us-east-1").strip()
            aws_endpoint_url = (form.get("aws_endpoint_url") or "").strip()

            await repo.set_setting("aws_access_key_id", aws_access_key_id)
            await repo.set_setting("aws_secret_access_key", aws_secret_access_key)
            await repo.set_setting("aws_bucket_name", aws_bucket_name)
            await repo.set_setting("aws_region", aws_region)
            await repo.set_setting("aws_endpoint_url", aws_endpoint_url)

            request.app.config.AWS_ACCESS_KEY_ID = aws_access_key_id
            request.app.config.AWS_SECRET_ACCESS_KEY = aws_secret_access_key
            request.app.config.AWS_BUCKET_NAME = aws_bucket_name
            request.app.config.AWS_REGION = aws_region
            request.app.config.AWS_ENDPOINT_URL = aws_endpoint_url

            if hasattr(request.app.storage, "reload_backends"):
                request.app.storage.reload_backends()

            message = "Identifiants et paramètres AWS S3 mis à jour avec succès."

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_storage_s3", context={
            "settings": settings,
            "message": message,
            "error": error
        })
        page = Page("Configuration AWS S3", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_storage_gcs(request: Request, response: Response):
        """Configuration spécifique de Google Cloud Storage."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            gcs_bucket_name = (form.get("gcs_bucket_name") or "").strip()
            gcs_credentials_path = (form.get("gcs_credentials_path") or "").strip()

            await repo.set_setting("gcs_bucket_name", gcs_bucket_name)
            await repo.set_setting("gcs_credentials_path", gcs_credentials_path)

            request.app.config.GCS_BUCKET_NAME = gcs_bucket_name
            request.app.config.GOOGLE_APPLICATION_CREDENTIALS = gcs_credentials_path

            if hasattr(request.app.storage, "reload_backends"):
                request.app.storage.reload_backends()

            message = "Paramètres Google Cloud Storage mis à jour avec succès."

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_storage_gcs", context={
            "settings": settings,
            "message": message,
            "error": error
        })
        page = Page("Configuration Google Cloud Storage", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_storage_toggle(request: Request, response: Response):
        """Bascule l'état d'activation d'un service de stockage."""
        from quart import request as quart_req
        import json
        from base.repositories.setting_repository import SettingRepository
        from base.services.storage_service_registry import StorageServiceRegistry

        repo = SettingRepository(request.module)
        registry = StorageServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = registry.normalize_id(data.get("service_id") or "")
        if not service_id:
            return response.redirect("/admin/base/settings/storage")

        active_ids = await registry.get_active_service_ids(repo)
        if service_id in active_ids:
            if len(active_ids) > 1:
                active_ids.remove(service_id)
        else:
            active_ids.append(service_id)

        await repo.set_setting("active_storage_services", json.dumps(active_ids))

        # Si le mode désactivé était le mode par défaut, réassigner le premier mode actif
        default_id = await registry.get_default_service_id(repo)
        if default_id not in active_ids and active_ids:
            new_default = active_ids[0]
            await repo.set_setting("default_storage_backend", new_default)
            await repo.set_setting("mode_storage", new_default)
            request.app.config.DEFAULT_STORAGE_BACKEND = new_default
            request.app.config.TYPE_STORAGE = new_default

        if hasattr(request.app.storage, "reload_backends"):
            request.app.storage.reload_backends()

        return response.redirect("/admin/base/settings/storage")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_storage_set_default(request: Request, response: Response):
        """Définit le service de stockage par défaut du système."""
        from quart import request as quart_req
        import json
        from base.repositories.setting_repository import SettingRepository
        from base.services.storage_service_registry import StorageServiceRegistry

        repo = SettingRepository(request.module)
        registry = StorageServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = registry.normalize_id(data.get("service_id") or "")
        if service_id:
            active_ids = await registry.get_active_service_ids(repo)
            if service_id not in active_ids:
                active_ids.append(service_id)
                await repo.set_setting("active_storage_services", json.dumps(active_ids))

            await repo.set_setting("default_storage_backend", service_id)
            await repo.set_setting("mode_storage", service_id)
            request.app.config.DEFAULT_STORAGE_BACKEND = service_id
            request.app.config.TYPE_STORAGE = service_id

            if hasattr(request.app.storage, "reload_backends"):
                request.app.storage.reload_backends()

        return response.redirect("/admin/base/settings/storage")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_cache(request: Request, response: Response):
        """
        Hub catalogue des moteurs de mise en cache.
        Règle d'architecture : UN SEUL backend actif à la fois (single active backend).
        """
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.cache_service_registry import CacheServiceRegistry

        repo = SettingRepository(request.module)
        registry = CacheServiceRegistry.get_instance(request.app)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            active_service = (form.get("active_service") or form.get("mode_cache") or "local_memory").strip()
            ok = await registry.set_active_service(repo, active_service)
            if ok:
                message = f"Backend de cache basculé avec succès sur '{active_service}'."
            else:
                error = f"Impossible d'activer le backend de cache '{active_service}'."

        settings = await repo.get_all_settings()
        services = await registry.list_services_enriched(repo)
        active_id = await registry.get_active_service_id(repo)

        content = Component(module_name="base", name="admin_settings_cache", context={
            "settings": settings,
            "services": services,
            "active_id": active_id,
            "message": message,
            "error": error
        })
        page = Page("Configuration du Cache", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_cache_activate(request: Request, response: Response):
        """Active exclusivement un moteur de cache spécifique."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.cache_service_registry import CacheServiceRegistry

        repo = SettingRepository(request.module)
        registry = CacheServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = (data.get("service_id") or quart_req.args.get("id") or "local_memory").strip()
        await registry.set_active_service(repo, service_id)
        return response.redirect("/admin/base/settings/cache")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_cache_memory(request: Request, response: Response):
        """Configuration spécifique du cache en mémoire vive locale (RAM)."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_cache_memory", context={
            "settings": settings,
            "message": message,
            "error": error
        })
        page = Page("Cache Mémoire Locale", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_cache_redis(request: Request, response: Response):
        """Configuration spécifique du serveur de cache Redis."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from core.utils import is_docker

        repo = SettingRepository(request.module)
        message = None
        error = None

        is_docker_env = is_docker(request.app)
        default_redis_host = "host.docker.internal" if is_docker_env else "localhost"

        if quart_req.method == "POST":
            form = await quart_req.form
            redis_host = (form.get("redis_host") or default_redis_host).strip()
            redis_port = (form.get("redis_port") or "6379").strip()
            redis_password = (form.get("redis_password") or "").strip()
            redis_db = (form.get("redis_db") or "0").strip()

            await repo.set_setting("redis_host", redis_host)
            await repo.set_setting("redis_port", redis_port)
            await repo.set_setting("redis_password", redis_password)
            await repo.set_setting("redis_db", redis_db)

            request.app.config.REDIS_HOST = redis_host
            request.app.config.REDIS_PORT = redis_port
            request.app.config.REDIS_PASSWORD = redis_password
            request.app.config.REDIS_DB = redis_db

            # Si redis est le cache actif, recharger
            active_cache = await repo.get_setting("active_cache_backend") or await repo.get_setting("mode_cache")
            if active_cache == "redis" and hasattr(request.app, "cache") and hasattr(request.app.cache, "reload_backend"):
                request.app.cache.reload_backend(
                    type="redis",
                    host=redis_host,
                    port=int(redis_port) if redis_port.isdigit() else 6379,
                    password=redis_password or None,
                    db=int(redis_db) if redis_db.isdigit() else 0
                )

            message = "Paramètres de connexion Redis enregistrés avec succès."

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_cache_redis", context={
            "settings": settings,
            "default_redis_host": default_redis_host,
            "is_docker": is_docker_env,
            "message": message,
            "error": error
        })
        page = Page("Configuration Serveur Redis", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_cache_file(request: Request, response: Response):
        """Configuration spécifique du cache système sur fichiers locaux."""
        from quart import request as quart_req
        import os
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            cache_dir = (form.get("file_cache_dir") or ".cache_storage").strip()
            await repo.set_setting("file_cache_dir", cache_dir)
            request.app.config.FILE_CACHE_DIR = cache_dir

            active_cache = await repo.get_setting("active_cache_backend") or await repo.get_setting("mode_cache")
            if active_cache == "file" and hasattr(request.app, "cache") and hasattr(request.app.cache, "reload_backend"):
                request.app.cache.reload_backend(type="file", cache_dir=cache_dir)

            message = "Répertoire de cache sur fichiers mis à jour avec succès."

        settings = await repo.get_all_settings()
        cache_dir = settings.get("file_cache_dir") or ".cache_storage"

        stats = {
            "path": os.path.abspath(cache_dir),
            "exists": os.path.exists(cache_dir),
            "file_count": 0,
            "total_size_kb": 0.0
        }
        if stats["exists"]:
            try:
                count = 0
                total_bytes = 0
                for root, dirs, files in os.walk(cache_dir):
                    count += len(files)
                    for f in files:
                        try:
                            total_bytes += os.path.getsize(os.path.join(root, f))
                        except Exception:
                            pass
                stats["file_count"] = count
                stats["total_size_kb"] = round(total_bytes / 1024, 2)
            except Exception:
                pass

        content = Component(module_name="base", name="admin_settings_cache_file", context={
            "settings": settings,
            "cache_dir": cache_dir,
            "stats": stats,
            "message": message,
            "error": error
        })
        page = Page("Configuration Cache Fichiers", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_cache_clear(request: Request, response: Response):
        """Purge et vide complètement le cache actif du système."""
        from quart import request as quart_req
        if hasattr(request.app, "cache") and hasattr(request.app.cache, "clear"):
            request.app.cache.clear()

        referer = quart_req.headers.get("Referer") or "/admin/base/settings/cache"
        return response.redirect(referer)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_tasks(request: Request, response: Response):
        """
        Hub catalogue des moteurs d'exécution de tâches en arrière-plan.
        Règle d'architecture : UN SEUL backend actif à la fois (single active backend).
        """
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.task_service_registry import TaskServiceRegistry

        repo = SettingRepository(request.module)
        registry = TaskServiceRegistry.get_instance(request.app)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            active_service = (form.get("active_service") or form.get("task_backend") or "internal").strip()
            ok = await registry.set_active_service(repo, active_service)
            if ok:
                message = f"Moteur de tâches basculé avec succès sur '{active_service}'."
            else:
                error = f"Impossible d'activer le moteur de tâches '{active_service}'."

        settings = await repo.get_all_settings()
        services = await registry.list_services_enriched(repo)
        active_id = await registry.get_active_service_id(repo)

        content = Component(module_name="base", name="admin_settings_tasks", context={
            "settings": settings,
            "services": services,
            "active_id": active_id,
            "message": message,
            "error": error
        })
        page = Page("Moteur de Tâches", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_tasks_activate(request: Request, response: Response):
        """Active exclusivement un moteur de tâches spécifique."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from base.services.task_service_registry import TaskServiceRegistry

        repo = SettingRepository(request.module)
        registry = TaskServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = (data.get("service_id") or quart_req.args.get("id") or "internal").strip()
        await registry.set_active_service(repo, service_id)
        return response.redirect("/admin/base/settings/tasks")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_tasks_internal(request: Request, response: Response):
        """Configuration spécifique du moteur de tâches interne (asyncio)."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from core.utils import is_docker

        repo = SettingRepository(request.module)
        message = None
        error = None

        is_docker_env = is_docker(request.app)
        default_redis_host = "host.docker.internal" if is_docker_env else "localhost"

        if quart_req.method == "POST":
            form = await quart_req.form
            workers = (form.get("task_internal_workers") or "2").strip()
            queue_mode = (form.get("task_internal_queue_mode") or "auto").strip().lower()
            redis_host = (form.get("task_internal_redis_host") or default_redis_host).strip()
            redis_port = (form.get("task_internal_redis_port") or "6379").strip()
            redis_password = (form.get("task_internal_redis_password") or "").strip()
            redis_db = (form.get("task_internal_redis_db") or "0").strip()
            redis_key = (form.get("task_internal_redis_key") or "melodi:tasks:internal_queue").strip()

            await repo.set_setting("task_internal_workers", workers)
            await repo.set_setting("task_internal_queue_mode", queue_mode)
            await repo.set_setting("task_internal_redis_host", redis_host)
            await repo.set_setting("task_internal_redis_port", redis_port)
            await repo.set_setting("task_internal_redis_password", redis_password)
            await repo.set_setting("task_internal_redis_db", redis_db)
            await repo.set_setting("task_internal_redis_key", redis_key)

            request.app.config.TASK_INTERNAL_WORKERS = workers
            request.app.config.TASK_INTERNAL_QUEUE_MODE = queue_mode
            request.app.config.TASK_INTERNAL_REDIS_HOST = redis_host
            request.app.config.TASK_INTERNAL_REDIS_PORT = redis_port
            request.app.config.TASK_INTERNAL_REDIS_PASSWORD = redis_password
            request.app.config.TASK_INTERNAL_REDIS_DB = redis_db
            request.app.config.TASK_INTERNAL_REDIS_KEY = redis_key

            if hasattr(request.app, "task_manager") and hasattr(request.app.task_manager, "reload_backend"):
                request.app.task_manager.reload_backend(
                    name="internal",
                    num_workers=int(workers) if workers.isdigit() else 2,
                    queue_mode=queue_mode,
                    redis_host=redis_host,
                    redis_port=int(redis_port) if redis_port.isdigit() else 6379,
                    redis_password=redis_password or None,
                    redis_db=int(redis_db) if redis_db.isdigit() else 0,
                    redis_queue_key=redis_key
                )

            message = "Paramètres du moteur de tâches interne enregistrés avec succès."

        settings = await repo.get_all_settings()

        # Récupération des statistiques en direct du moteur interne
        stats = {}
        if hasattr(request.app, "task_manager"):
            try:
                backend = request.app.task_manager.get_backend("internal")
                if hasattr(backend, "test_backend"):
                    stats = await backend.test_backend()
            except Exception:
                stats = {}

        content = Component(module_name="base", name="admin_settings_tasks_internal", context={
            "settings": settings,
            "default_redis_host": default_redis_host,
            "is_docker": is_docker_env,
            "stats": stats,
            "message": message,
            "error": error
        })
        page = Page("Moteur Interne asyncio", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_tasks_taskiq(request: Request, response: Response):
        """Configuration spécifique du moteur de tâches distribué Taskiq + Redis."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from core.utils import is_docker

        repo = SettingRepository(request.module)
        message = None
        error = None

        is_docker_env = is_docker(request.app)
        default_redis_host = "host.docker.internal" if is_docker_env else "localhost"

        if quart_req.method == "POST":
            form = await quart_req.form
            redis_host = (form.get("redis_host") or default_redis_host).strip()
            redis_port = (form.get("redis_port") or "6379").strip()
            redis_password = (form.get("redis_password") or "").strip()
            redis_db = (form.get("redis_db") or "0").strip()
            taskiq_broker_url = (form.get("taskiq_broker_url") or form.get("celery_broker_url") or "").strip()

            await repo.set_setting("redis_host", redis_host)
            await repo.set_setting("redis_port", redis_port)
            await repo.set_setting("redis_password", redis_password)
            await repo.set_setting("redis_db", redis_db)
            await repo.set_setting("taskiq_broker_url", taskiq_broker_url)
            await repo.set_setting("celery_broker_url", taskiq_broker_url)

            request.app.config.REDIS_HOST = redis_host
            request.app.config.REDIS_PORT = redis_port
            request.app.config.REDIS_PASSWORD = redis_password
            request.app.config.REDIS_DB = redis_db
            request.app.config.TASKIQ_BROKER_URL = taskiq_broker_url
            request.app.config.CELERY_BROKER_URL = taskiq_broker_url

            active_task = await repo.get_setting("active_task_backend") or await repo.get_setting("task_backend")
            if active_task in ("taskiq", "celery") and hasattr(request.app, "task_manager") and hasattr(request.app.task_manager, "reload_backend"):
                request.app.task_manager.reload_backend(
                    name=active_task,
                    redis_host=redis_host,
                    redis_port=int(redis_port) if redis_port.isdigit() else 6379,
                    redis_password=redis_password or None,
                    redis_db=int(redis_db) if redis_db.isdigit() else 0,
                    broker_url=taskiq_broker_url or None
                )

            message = "Paramètres Taskiq & Redis enregistrés avec succès."

        settings = await repo.get_all_settings()
        content = Component(module_name="base", name="admin_settings_tasks_taskiq", context={
            "settings": settings,
            "default_redis_host": default_redis_host,
            "is_docker": is_docker_env,
            "message": message,
            "error": error
        })
        page = Page("Configuration Taskiq + Redis", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_tasks_celery(request: Request, response: Response):
        """Redirection / compatibilité ascendante pour l'ancienne route Celery."""
        from quart import redirect
        return redirect("/admin/base/settings/tasks/taskiq")


    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_email(request: Request, response: Response):
        """
        Hub central de gestion des modes de transport d'e-mails.
        Permet d'activer/désactiver simultanément plusieurs modes et de définir le mode par défaut.
        """
        from quart import request as quart_req
        import json
        from base.repositories.setting_repository import SettingRepository
        from base.services.email_service_registry import EmailServiceRegistry

        repo = SettingRepository(request.module)
        registry = EmailServiceRegistry.get_instance(request.app)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            selected_active = form.getlist("active_services") if hasattr(form, "getlist") else form.get("active_services")
            if isinstance(selected_active, str):
                selected_active = [selected_active]
            elif not selected_active:
                selected_active = ["smtp"]

            default_service = form.get("default_service") or "smtp"
            if default_service not in selected_active:
                selected_active.append(default_service)

            await repo.set_setting("active_email_services", json.dumps(selected_active))
            await repo.set_setting("default_email_backend", default_service)
            await repo.set_setting("mode_email", default_service)

            request.app.config.DEFAULT_EMAIL_BACKEND = default_service
            request.app.config.EMAIL_MODE = default_service

            if hasattr(request.app, "mail_service") and hasattr(request.app.mail_service, "reload_providers"):
                request.app.mail_service.reload_providers()

            message = "Modes de transport d'e-mails et service par défaut mis à jour avec succès."

        settings = await repo.get_all_settings()
        services = await registry.list_services_enriched(repo)

        content = Component(module_name="base", name="admin_settings_email", context={
            "settings": settings,
            "services": services,
            "message": message,
            "error": error
        })
        page = Page("Gestion des Modes de Transport d'E-mails", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_email_ses(request: Request, response: Response):
        """Configuration spécifique d'Amazon Simple Email Service (SES)."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            aws_access_key_id = (form.get("aws_ses_access_key_id") or "").strip()
            aws_secret_access_key = (form.get("aws_ses_secret_access_key") or "").strip()
            aws_region = (form.get("aws_ses_region") or "us-east-1").strip()
            default_sender = (form.get("aws_ses_default_sender") or "").strip()

            await repo.set_setting("aws_ses_access_key_id", aws_access_key_id)
            await repo.set_setting("aws_ses_secret_access_key", aws_secret_access_key)
            await repo.set_setting("aws_ses_region", aws_region)
            await repo.set_setting("aws_ses_default_sender", default_sender)

            request.app.config.AWS_SES_ACCESS_KEY_ID = aws_access_key_id
            request.app.config.AWS_SES_SECRET_ACCESS_KEY = aws_secret_access_key
            request.app.config.AWS_SES_REGION = aws_region
            request.app.config.AWS_SES_DEFAULT_SENDER = default_sender

            if hasattr(request.app, "mail_service") and hasattr(request.app.mail_service, "reload_providers"):
                request.app.mail_service.reload_providers()

            message = "Configuration Amazon SES enregistrée avec succès."

        settings = await repo.get_all_settings()

        content = Component(module_name="base", name="admin_settings_email_ses", context={
            "settings": settings,
            "message": message,
            "error": error
        })
        page = Page("Configuration Amazon SES", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_email_postfix(request: Request, response: Response):
        """Configuration spécifique du service Postfix / Sendmail local."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository

        repo = SettingRepository(request.module)
        message = None
        error = None

        if quart_req.method == "POST":
            form = await quart_req.form
            postfix_host = (form.get("postfix_host") or "localhost").strip()
            postfix_port = (form.get("postfix_port") or "25").strip()

            await repo.set_setting("postfix_host", postfix_host)
            await repo.set_setting("postfix_port", postfix_port)

            request.app.config.POSTFIX_HOST = postfix_host
            request.app.config.POSTFIX_PORT = int(postfix_port) if postfix_port.isdigit() else 25

            if hasattr(request.app, "mail_service") and hasattr(request.app.mail_service, "reload_providers"):
                request.app.mail_service.reload_providers()

            message = "Configuration Postfix enregistrée avec succès."

        settings = await repo.get_all_settings()

        content = Component(module_name="base", name="admin_settings_email_postfix", context={
            "settings": settings,
            "message": message,
            "error": error
        })
        page = Page("Configuration Postfix Local", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_email_toggle(request: Request, response: Response):
        """Bascule l'état d'activation d'un service d'e-mail."""
        from quart import request as quart_req
        import json
        from base.repositories.setting_repository import SettingRepository
        from base.services.email_service_registry import EmailServiceRegistry

        repo = SettingRepository(request.module)
        registry = EmailServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = registry.normalize_id(data.get("service_id") or "")
        if not service_id:
            return response.redirect("/admin/base/settings/email")

        active_ids = await registry.get_active_service_ids(repo)
        if service_id in active_ids:
            if len(active_ids) > 1:
                active_ids.remove(service_id)
        else:
            active_ids.append(service_id)

        await repo.set_setting("active_email_services", json.dumps(active_ids))

        default_id = await registry.get_default_service_id(repo)
        if default_id not in active_ids and active_ids:
            new_default = active_ids[0]
            await repo.set_setting("default_email_backend", new_default)
            await repo.set_setting("mode_email", new_default)
            request.app.config.DEFAULT_EMAIL_BACKEND = new_default
            request.app.config.EMAIL_MODE = new_default

        if hasattr(request.app, "mail_service") and hasattr(request.app.mail_service, "reload_providers"):
            request.app.mail_service.reload_providers()

        return response.redirect("/admin/base/settings/email")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_email_set_default(request: Request, response: Response):
        """Définit le service d'e-mail par défaut."""
        from quart import request as quart_req
        import json
        from base.repositories.setting_repository import SettingRepository
        from base.services.email_service_registry import EmailServiceRegistry

        repo = SettingRepository(request.module)
        registry = EmailServiceRegistry.get_instance(request.app)

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        service_id = registry.normalize_id(data.get("service_id") or "")
        if service_id:
            active_ids = await registry.get_active_service_ids(repo)
            if service_id not in active_ids:
                active_ids.append(service_id)
                await repo.set_setting("active_email_services", json.dumps(active_ids))

            await repo.set_setting("default_email_backend", service_id)
            await repo.set_setting("mode_email", service_id)
            request.app.config.DEFAULT_EMAIL_BACKEND = service_id
            request.app.config.EMAIL_MODE = service_id

            if hasattr(request.app, "mail_service") and hasattr(request.app.mail_service, "reload_providers"):
                request.app.mail_service.reload_providers()

        return response.redirect("/admin/base/settings/email")


    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_test_connection(request: Request, response: Response):
        from quart import request as quart_req, jsonify
        from core.cache import Cache
        from core.file_management import Storage
        from core.utils import is_docker
        import httpx

        is_docker_env = is_docker(request.app)
        default_redis_host = "host.docker.internal" if is_docker_env else "localhost"

        data = await quart_req.get_json(silent=True) or {}
        if not data:
            form = await quart_req.form
            data = form.to_dict()

        target_type = data.get("type") or data.get("target") or "cache"

        if target_type == "cache":
            mode_cache = data.get("mode_cache") or "local_memory"
            raw_host = (data.get("redis_host") or "").strip()
            redis_host = default_redis_host if (not raw_host or (is_docker_env and raw_host == "localhost")) else raw_host
            redis_port = data.get("redis_port") or "6379"
            redis_password = (data.get("redis_password") or "").strip()
            redis_db = data.get("redis_db") or "0"
            custom_cache_module = (data.get("custom_cache_module") or "").strip()

            result = await Cache.test_backend(
                type=mode_cache,
                app=request.app,
                host=redis_host,
                port=int(redis_port) if str(redis_port).isdigit() else 6379,
                password=redis_password or None,
                db=int(redis_db) if str(redis_db).isdigit() else 0,
                target_module=custom_cache_module
            )
            return jsonify(result)

        elif target_type == "storage":
            mode_storage = data.get("mode_storage") or "local"
            aws_access_key_id = (data.get("aws_access_key_id") or "").strip()
            aws_secret_access_key = (data.get("aws_secret_access_key") or "").strip()
            aws_bucket_name = (data.get("aws_bucket_name") or "").strip()
            aws_region = (data.get("aws_region") or "us-east-1").strip()
            aws_endpoint_url = (data.get("aws_endpoint_url") or "").strip()
            gcs_bucket_name = (data.get("gcs_bucket_name") or "").strip()
            gcs_credentials_path = (data.get("gcs_credentials_path") or "").strip()
            custom_storage_module = (data.get("custom_storage_module") or "").strip()

            result = await Storage.test_connection(
                type=mode_storage,
                app=request.app,
                aws_access_key_id=aws_access_key_id,
                aws_secret_access_key=aws_secret_access_key,
                aws_bucket_name=aws_bucket_name,
                aws_region=aws_region,
                aws_endpoint_url=aws_endpoint_url,
                gcs_bucket_name=gcs_bucket_name,
                gcs_credentials_path=gcs_credentials_path,
                target_module=custom_storage_module
            )
            return jsonify(result)

        elif target_type in ["process_manager", "sidecar"]:
            import time
            start = time.perf_counter()
            pm_mode = data.get("process_manager_mode") or data.get("sidecar_mode") or "native"
            if pm_mode in ["disabled", "none", "off"]:
                return jsonify({"success": True, "message": "Le Process Manager est désactivé.", "ping_ms": 0})
            elif pm_mode == "custom_module":
                mod = data.get("custom_process_manager_module") or data.get("custom_sidecar_module") or ""
                return jsonify({"success": bool(mod), "message": f"Process Manager délégué au module '{mod}'." if mod else "Aucun module Process Manager spécifié.", "ping_ms": 0})
            
            port = request.app.process_manager_port or request.app.sidecar_port or ((request.app.running_port + 1) if getattr(request.app, "running_port", None) else 8001)
            # Check /api/health (standalone process manager) or /internal/health
            url = f"http://127.0.0.1:{port}/api/health"
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    try:
                        res = await client.get(url)
                    except Exception:
                        url = f"http://127.0.0.1:{port}/internal/health"
                        res = await client.get(url)

                    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                    if res.status_code == 200:
                        return jsonify({"success": True, "message": f"Service Process Manager en ligne sur le port {port}.", "ping_ms": elapsed_ms})
                    else:
                        return jsonify({"success": False, "message": f"Code HTTP {res.status_code} reçu du Process Manager sur le port {port}.", "ping_ms": elapsed_ms})
            except Exception as exc:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                return jsonify({"success": False, "message": f"Impossible de contacter le Process Manager ({port}): {exc}", "ping_ms": elapsed_ms})

        elif target_type in ["websocket_redis", "redis_check"]:
            import time
            start = time.perf_counter()
            r_host = (data.get("redis_host") or "localhost").strip()
            r_port = int(data.get("redis_port") or 6379)
            r_pass = (data.get("redis_password") or "").strip() or None
            try:
                import redis.asyncio as aioredis
                client = aioredis.Redis(host=r_host, port=r_port, password=r_pass, socket_timeout=3.0)
                pong = await client.ping()
                await client.aclose()
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                return jsonify({
                    "success": True,
                    "message": f"Connexion au serveur Redis réussie sur {r_host}:{r_port} ({pong}).",
                    "ping_ms": elapsed_ms
                })
            except Exception as exc:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                return jsonify({
                    "success": False,
                    "message": f"Échec de connexion Redis sur {r_host}:{r_port} : {exc}",
                    "ping_ms": elapsed_ms
                })

        elif target_type == "websocket":
            import time
            start = time.perf_counter()
            ws_mode = data.get("websocket_mode") or "native"
            if ws_mode in ["disabled", "none", "off"]:
                return jsonify({"success": True, "message": "Le WebSocket est désactivé.", "ping_ms": 0})
            elif ws_mode == "custom_module":
                mod = data.get("custom_websocket_module") or ""
                return jsonify({"success": bool(mod), "message": f"WebSocket délégué au module '{mod}'." if mod else "Aucun module WebSocket spécifié.", "ping_ms": 0})
            
            raw_host = (data.get("websocket_host") or "").strip()
            raw_port = str(data.get("websocket_port") or "").strip()
            raw_secret = (data.get("websocket_secret") or "").strip()

            target_host = raw_host or getattr(request.app.config, "WEBSOCKET_HOST", "127.0.0.1") or "127.0.0.1"
            if raw_port and raw_port.isdigit():
                target_port = int(raw_port)
            else:
                target_port = getattr(request.app, "websocket_port", None) or 8070
            target_secret = raw_secret or getattr(request.app, "websocket_secret", None) or "melodi_ws_secret_456"

            url = f"http://{target_host}:{target_port}/internal/health"
            headers = {"X-Internal-Secret": target_secret}
            try:
                async with httpx.AsyncClient(timeout=3.0) as client:
                    res = await client.get(url, headers=headers)
                    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                    if res.status_code == 200:
                        health = res.json()
                        mode_label = health.get("scale_mode", "autonome")
                        redis_info = f", Redis: {health.get('redis_status')}" if mode_label == "scalable" else ""
                        return jsonify({
                            "success": True,
                            "message": f"Service WebSocket opérationnel sur {target_host}:{target_port} (Mode: {mode_label}{redis_info}).",
                            "ping_ms": elapsed_ms,
                            "details": health
                        })
                    else:
                        return jsonify({
                            "success": False,
                            "message": f"Code HTTP {res.status_code} reçu du service WebSocket sur {target_host}:{target_port}.",
                            "ping_ms": elapsed_ms
                        })
            except Exception as exc:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                return jsonify({
                    "success": False,
                    "message": f"Impossible de contacter le service WebSocket sur {target_host}:{target_port} : {exc}",
                    "ping_ms": elapsed_ms
                })

        elif target_type == "email":
            import time
            start = time.perf_counter()
            mode_email = data.get("mode_email") or data.get("provider") or "smtp"
            if mode_email == "custom_module":
                mod = data.get("custom_email_module") or ""
                return jsonify({"success": bool(mod), "message": f"Transport Email délégué au module '{mod}'." if mod else "Aucun module Email spécifié.", "ping_ms": 0})
            elif mode_email in ["ses", "amazon_ses"]:
                if hasattr(request.app, "mail_service"):
                    ok = await request.app.mail_service.test_connection(provider="ses")
                    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                    return jsonify({"success": ok, "message": "Connexion à Amazon SES réussie." if ok else "Échec de connexion à Amazon SES (vérifiez vos identifiants ou boto3).", "ping_ms": elapsed_ms})
                return jsonify({"success": False, "message": "MailService non initialisé.", "ping_ms": 0})
            elif mode_email in ["postfix", "sendmail"]:
                if hasattr(request.app, "mail_service"):
                    ok = await request.app.mail_service.test_connection(provider="postfix")
                    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                    return jsonify({"success": ok, "message": "Connexion à l'agent Postfix réussie." if ok else "Impossible de se connecter au serveur Postfix local.", "ping_ms": elapsed_ms})
                return jsonify({"success": False, "message": "MailService non initialisé.", "ping_ms": 0})
            else:
                from base.repositories.smtp_repository import SmtpRepository
                smtp_repo = SmtpRepository(request.module)
                accounts = await smtp_repo.get_all_accounts()
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                if accounts:
                    return jsonify({"success": True, "message": f"{len(accounts)} compte(s) SMTP configuré(s) et prêt(s).", "ping_ms": elapsed_ms})
                else:
                    return jsonify({"success": False, "message": "Aucun compte SMTP actif configuré.", "ping_ms": elapsed_ms})

        elif target_type in ["tasks", "task", "tasks_internal"]:
            task_backend = data.get("task_backend") or ("internal" if target_type == "tasks_internal" else "internal")
            raw_task_host = (data.get("redis_host") or "").strip()
            redis_host = default_redis_host if (not raw_task_host or (is_docker_env and raw_task_host == "localhost")) else raw_task_host
            redis_port = int(data.get("redis_port", 6379)) if str(data.get("redis_port")).isdigit() else 6379
            redis_password = (data.get("redis_password") or "").strip()
            redis_db = int(data.get("redis_db", 0)) if str(data.get("redis_db")).isdigit() else 0
            custom_task_module = (data.get("custom_task_module") or "").strip()
            queue_mode = (data.get("queue_mode") or data.get("task_internal_queue_mode") or "auto").strip().lower()
            num_workers = int(data.get("num_workers") or data.get("task_internal_workers") or 2)
            redis_queue_key = (data.get("redis_queue_key") or data.get("task_internal_redis_key") or "melodi:tasks:internal_queue").strip()

            broker_url = (data.get("broker_url") or data.get("taskiq_broker_url") or data.get("celery_broker_url") or "").strip()

            if hasattr(request.app, "task_manager"):
                result = await request.app.task_manager.test_backend(
                    name=task_backend,
                    broker_url=broker_url or None,
                    redis_host=redis_host,
                    redis_port=redis_port,
                    redis_password=redis_password,
                    redis_db=redis_db,
                    custom_task_module=custom_task_module,
                    queue_mode=queue_mode,
                    num_workers=num_workers,
                    redis_queue_key=redis_queue_key
                )
                return jsonify(result)
            return jsonify({"success": False, "message": "TaskManager non initialisé.", "ping_ms": 0})

        return jsonify({"success": False, "message": "Type de test non pris en charge.", "ping_ms": 0})

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_server(request: Request, response: Response):
        """Configuration du serveur ASGI Hypercorn et du nombre de workers."""
        from quart import request as quart_req
        from base.repositories.setting_repository import SettingRepository
        from core.utils import get_config, save_config, get_cpu_count, get_memory_info

        repo = SettingRepository(request.module)
        message = None
        error = None

        cpu_count = get_cpu_count() or 1
        try:
            mem = get_memory_info()
            ram_total_gb = round(mem.total / (1024 ** 3), 1)
            ram_available_gb = round(mem.available / (1024 ** 3), 1)
        except Exception:
            ram_total_gb = 2.0
            ram_available_gb = 1.0

        recommended_workers = max(1, min(cpu_count * 2, max(1, cpu_count)))

        if quart_req.method == "POST":
            form = await quart_req.form
            raw_workers = form.get("num_workers", "1").strip()
            try:
                num_workers = max(1, min(64, int(raw_workers)))
            except ValueError:
                num_workers = 1

            # Sauvegarde dans le fichier de configuration (lu au boot par scripts/start.py)
            save_config("num_workers", num_workers)
            # Sauvegarde dans la base de données
            await repo.set_setting("num_workers", str(num_workers))

            # Mise à jour immédiate dans running_config
            if hasattr(request.app, "running_config") and isinstance(request.app.running_config, dict):
                request.app.running_config["workers"] = num_workers

            message = f"Nombre de workers Hypercorn enregistré avec succès ({num_workers} worker{'s' if num_workers > 1 else ''}). Veuillez redémarrer l'instance serveur pour appliquer cette modification."

        db_workers = await repo.get_setting("num_workers")
        file_workers = get_config("num_workers")
        running_workers = getattr(request.app, "running_config", {}).get("workers") if hasattr(request.app, "running_config") and isinstance(request.app.running_config, dict) else None

        current_workers = 1
        for val in [db_workers, file_workers, running_workers]:
            if val is not None:
                try:
                    current_workers = int(str(val).strip())
                    break
                except (ValueError, TypeError):
                    continue

        content = Component(module_name="base", name="admin_settings_server", context={
            "num_workers": current_workers,
            "cpu_count": cpu_count,
            "ram_total_gb": ram_total_gb,
            "ram_available_gb": ram_available_gb,
            "recommended_workers": recommended_workers,
            "message": message,
            "error": error
        })
        page = Page("Serveur ASGI & Workers Hypercorn", admin_layout(content))
        return await response.render_page(page)

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_settings_workers(request: Request, response: Response):
        """Redirection de commodité / alias pour la gestion des workers."""
        return response.redirect("/admin/base/settings/server")



