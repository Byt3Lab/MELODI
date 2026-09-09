from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout

class SettingsWebController:
    @staticmethod
    async def admin_settings(request: Request, response: Response):
        is_dev = request.app.server.app.debug
        content = Component(module_name="base", name="admin_settings", context={
            "is_dev": is_dev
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
                    from core.utils import write_file, join_paths
                    if branch.currency_code:
                        cur_path = join_paths(request.app.config.PATH_DIR_CONFIG, "currency.txt")
                        write_file(path_file=cur_path, content=branch.currency_code.strip().upper())
                        request.app.config.CURRENCY = branch.currency_code.strip().upper()
                        
                    legacy_data = {
                        "name": branch.name,
                        "address": branch.street,
                        "email": branch.email
                    }
                    request.app.config.save_infos_org(legacy_data)
            
            lang_code = form.get("default_language")
            if lang_code:
                from core.utils import write_file, join_paths
                lang_path = join_paths(request.app.config.PATH_DIR_CONFIG, "lang.txt")
                write_file(path_file=lang_path, content=lang_code.strip().lower())
                request.app.config.LANG = lang_code.strip().lower()
                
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
            
            from core.utils import write_file, join_paths
            path = join_paths(request.app.config.PATH_DIR_CONFIG, "currency.txt")
            write_file(path_file=path, content=code)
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

        content = Component(module_name="base", name="admin_license", context={
            "instance_uuid": instance_uuid,
            "license_key": license_key,
            "license_status": license_status,
            "license_category": license_category,
            "license_plan": license_plan,
            "license_max_modules": license_max_modules,
            "license_last_synced_at": license_last_synced_at,
            "hub_url": hub_url,
            "available_hub_licenses": available_hub_licenses,
            "message": message,
            "error": error
        })
        page = Page("Gestion de la Licence ERP", admin_layout(content))
        return await response.render_page(page)

