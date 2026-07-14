"""
base/controllers/web/geo.py
============================
Contrôleur web Quart pour les pages d'administration géographique.

Routes (montées dans module.py) :
    GET/POST /admin/base/settings/geo              → page principale (onglets)
    POST     /admin/base/settings/geo/country/save
    POST     /admin/base/settings/geo/country/delete
    POST     /admin/base/settings/geo/region/save
    POST     /admin/base/settings/geo/region/delete
    POST     /admin/base/settings/geo/city/save
    POST     /admin/base/settings/geo/city/delete
    POST     /admin/base/settings/geo/zone/save
    POST     /admin/base/settings/geo/zone/delete
"""
import urllib.parse
from quart import request as quart_req
from core.routing import Request, Response
from core.routing.decorator import require_permission
from core.page_builder import Page, Component
from base.components import admin_layout
from base.repositories.geo_repository import GeoRepository


class GeoWebController:

    # ─── Page principale (tous les onglets) ─────────────────────────────────────

    @staticmethod
    @require_permission("base.settings:write")
    async def admin_geo(request: Request, response: Response):
        repo = GeoRepository(request.module)
        active_tab = request.query.get("tab") or "countries"
        error   = request.query.get("error")
        success = request.query.get("success")

        countries = await repo.get_all_countries()

        # Données additionnelles selon l'onglet actif
        filter_country_id = None
        filter_region_id  = None
        try:
            filter_country_id = int(request.query.get("country_id") or 0) or None
        except (ValueError, TypeError):
            pass
        filter_region_id = (request.query.get("region_id") or "").strip() or None

        regions = await repo.get_all_regions(country_id=filter_country_id)
        cities  = await repo.get_all_cities(region_id=filter_region_id)
        zones   = await repo.get_all_zones()

        # Toutes les régions pour le select du formulaire "Nouvelle ville"
        all_regions = await repo.get_all_regions()

        from core.utils.geo import load_countries as load_std_countries
        standard_countries = load_std_countries()

        # Devises prises en charge par l'organisation
        from base.models.currency_model import CurrencyModel
        from core.orm import select
        async with request.module.app.db.get_session() as session:
            currency_stmt = select(CurrencyModel).order_by(CurrencyModel.name)
            currency_res = await session.execute(currency_stmt)
            currencies_list = list(currency_res.scalars().all())

        content = Component(module_name="base", name="admin_geo", context={
            "active_tab":        active_tab,
            "error":             error,
            "success":           success,
            "countries":         countries,
            "regions":           regions,
            "cities":            cities,
            "zones":             zones,
            "all_regions":       all_regions,
            "filter_country_id": filter_country_id,
            "filter_region_id":  filter_region_id,
            "standard_countries": standard_countries,
            "currencies_list":   currencies_list,
        })
        page = Page("Géographie", admin_layout(content))
        return await response.render_page(page)

    # ─── Countries ──────────────────────────────────────────────────────────────

    @staticmethod
    @require_permission("base.settings:write")
    async def save_country(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        country_id = form.get("country_id")
        data = {
            "name":                    (form.get("name") or "").strip(),
            "code_iso":                (form.get("code_iso") or "").strip().upper(),
            "default_currency_code":   (form.get("default_currency_code") or None),
        }
        try:
            if country_id:
                await repo.update_country(int(country_id), data)
            else:
                await repo.create_country(data)
        except Exception as e:
            return response.redirect(
                f"/admin/base/settings/geo?tab=countries&error={urllib.parse.quote(str(e))}"
            )
        return response.redirect("/admin/base/settings/geo?tab=countries&success=Pays+enregistré")

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_country(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        country_id = form.get("country_id")
        if country_id:
            try:
                await repo.delete_country(int(country_id))
            except Exception as e:
                return response.redirect(
                    f"/admin/base/settings/geo?tab=countries&error={urllib.parse.quote(str(e))}"
                )
        return response.redirect("/admin/base/settings/geo?tab=countries&success=Pays+supprimé")

    # ─── Regions ────────────────────────────────────────────────────────────────

    @staticmethod
    @require_permission("base.settings:write")
    async def save_region(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        region_id = form.get("region_id")
        
        data = {
            "country_id": int(form.get("country_id") or 0),
            "name":       (form.get("name") or "").strip(),
        }
        
        try:
            if region_id:
                # Mise à jour
                await repo.update_region(region_id, data)
            else:
                # Création avec ID personnalisé
                custom_id = (form.get("custom_id") or "").strip()
                if not custom_id:
                    # Fallback au nom de la région si aucun ID fourni
                    custom_id = data["name"].lower().replace(" ", "_")
                data["id"] = custom_id
                await repo.create_region(data)
        except Exception as e:
            return response.redirect(
                f"/admin/base/settings/geo?tab=regions&error={urllib.parse.quote(str(e))}"
            )
        return response.redirect("/admin/base/settings/geo?tab=regions&success=Région+enregistrée")

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_region(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        region_id = form.get("region_id")
        if region_id:
            try:
                await repo.delete_region(region_id)
            except Exception as e:
                return response.redirect(
                    f"/admin/base/settings/geo?tab=regions&error={urllib.parse.quote(str(e))}"
                )
        return response.redirect("/admin/base/settings/geo?tab=regions&success=Région+supprimée")

    # ─── Cities ─────────────────────────────────────────────────────────────────

    @staticmethod
    @require_permission("base.settings:write")
    async def save_city(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        city_id = form.get("city_id")
        
        data = {
            "region_id":   (form.get("region_id") or ""),
            "name":        (form.get("name") or "").strip(),
            "postal_code": (form.get("postal_code") or None),
        }
        
        try:
            if city_id:
                # Mise à jour
                await repo.update_city(city_id, data)
            else:
                # Création avec ID personnalisé
                custom_id = (form.get("custom_id") or "").strip()
                if not custom_id:
                    # Fallback au nom de la ville si aucun ID fourni
                    custom_id = data["name"].lower().replace(" ", "_")
                data["id"] = custom_id
                await repo.create_city(data)
        except Exception as e:
            return response.redirect(
                f"/admin/base/settings/geo?tab=cities&error={urllib.parse.quote(str(e))}"
            )
        return response.redirect("/admin/base/settings/geo?tab=cities&success=Ville+enregistrée")

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_city(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        city_id = form.get("city_id")
        if city_id:
            try:
                await repo.delete_city(city_id)
            except Exception as e:
                return response.redirect(
                    f"/admin/base/settings/geo?tab=cities&error={urllib.parse.quote(str(e))}"
                )
        return response.redirect("/admin/base/settings/geo?tab=cities&success=Ville+supprimée")

    # ─── Geographic Zones ───────────────────────────────────────────────────────

    @staticmethod
    @require_permission("base.settings:write")
    async def save_zone(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        zone_id = form.get("zone_id")
        data = {
            "name":        (form.get("name") or "").strip(),
            "description": (form.get("description") or None),
        }
        # Récupérer les pays associés (cases à cocher multiples)
        country_ids_raw = form.getlist("country_ids")
        country_ids = []
        for cid in country_ids_raw:
            try:
                country_ids.append(int(cid))
            except (ValueError, TypeError):
                pass

        try:
            if zone_id:
                await repo.update_zone(int(zone_id), data)
                await repo.set_zone_countries(int(zone_id), country_ids)
            else:
                new_zone = await repo.create_zone(data)
                await repo.set_zone_countries(new_zone.id, country_ids)
        except Exception as e:
            return response.redirect(
                f"/admin/base/settings/geo?tab=zones&error={urllib.parse.quote(str(e))}"
            )
        return response.redirect("/admin/base/settings/geo?tab=zones&success=Zone+enregistrée")

    @staticmethod
    @require_permission("base.settings:write")
    async def delete_zone(request: Request, response: Response):
        repo = GeoRepository(request.module)
        form = await quart_req.form
        zone_id = form.get("zone_id")
        if zone_id:
            try:
                await repo.delete_zone(int(zone_id))
            except Exception as e:
                return response.redirect(
                    f"/admin/base/settings/geo?tab=zones&error={urllib.parse.quote(str(e))}"
                )
        return response.redirect("/admin/base/settings/geo?tab=zones&success=Zone+supprimée")
