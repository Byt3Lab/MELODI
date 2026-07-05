from core.routing.request import Request
from core.routing.response import Response
from core.routing import Request, Response
from core.routing.decorator import require_permission


class SettingsWebController:
    @staticmethod
    async def admin_settings(request: Request, response: Response):
        return await response.render_template("admin_settings")

    @staticmethod
    async def settings_widgets(request: Request, response: Response):
        return await response.render_template("admin_widgets")

    @staticmethod
    async def settings_web_sites(request: Request, response: Response):
        site_active = request.app.website_manager.site_active
        sites = request.app.website_manager.get_sites()
        return await response.render_template(
            "admin_web_sites",
        sites=sites,
        sites_len=len(sites),
        site_active=site_active,
    )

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
        return await response.render_template("admin_smtp_settings", accounts=accounts, error=error)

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
        if quart_req.method == "POST":
            form = await quart_req.form
            data = {
                "name": form.get("name"),
                "address": form.get("address"),
                "email": form.get("email")
            }
            request.app.config.save_infos_org(data)
            return response.redirect("/admin/base/settings")
            
        infos = request.app.config.infos_org or {}
        return await response.render_template("admin_settings_org", infos=infos)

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

        # GET request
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
        
        return await response.render_template(
            "admin_settings_currencies",
            currencies=currencies,
            all_standard_currencies=all_standard_currencies,
            currency_branches=currency_branches,
            default_currency=request.app.config.CURRENCY,
            error=error
        )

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
            # Check if any branch uses this currency
            async with request.module.app.db.get_session() as session:
                branch_stmt = select(func.count(BranchModel.branch_id)).filter_by(currency_code=code)
                branch_res = await session.execute(branch_stmt)
                count = branch_res.scalar() or 0
                
                if count > 0:
                    import urllib.parse
                    err_msg = "Impossible de supprimer la devise car elle est utilisée par une ou plusieurs agences."
                    return response.redirect(f"/admin/base/settings/currencies?error={urllib.parse.quote(err_msg)}")
                
                # Delete the currency
                stmt = sqla_delete(CurrencyModel).where(CurrencyModel.code == code)
                await session.execute(stmt)
                await session.commit()
                
        return response.redirect("/admin/base/settings/currencies")

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_set_default_currency(request: Request, response: Response):
        from quart import request as quart_req
        form = await quart_req.form
        code = (form.get("code") or "").strip().upper()
        if code:
            from core.utils import write_file, join_paths
            # Update the configuration file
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
                    # check if exchange rate exists
                    stmt = select(ExchangeRateModel).filter_by(from_currency=from_currency, to_currency=to_currency)
                    res = await session.execute(stmt)
                    existing = res.scalar()
                    if existing:
                        existing.rate = rate_val
                    else:
                        new_rate = ExchangeRateModel(from_currency=from_currency, to_currency=to_currency, rate=rate_val)
                        session.add(new_rate)
                        
                    # Save inverse rate if requested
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

        # GET request
        async with request.module.app.db.get_session() as session:
            stmt = select(ExchangeRateModel).order_by(ExchangeRateModel.from_currency, ExchangeRateModel.to_currency)
            res = await session.execute(stmt)
            rates = list(res.scalars().all())
            
            # Also get currencies to populate the dropdown selects
            cur_stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            cur_res = await session.execute(cur_stmt)
            currencies = list(cur_res.scalars().all())
            
        return await response.render_template(
            "admin_settings_exchange_rates",
            rates=rates,
            currencies=currencies
        )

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
