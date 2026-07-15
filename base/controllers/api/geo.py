"""
base/controllers/api/geo.py
============================
Contrôleur API Quart pour les endpoints de géographie en cascade.

Routes montées dans module.py via api_router :
    GET /api/base/geo/countries
    GET /api/base/geo/countries/<country_id>/regions
    GET /api/base/geo/regions/<region_id>/cities
    GET /api/base/geo/zones

Toutes les routes sont publiques (pas d'auth requise) car les données
géographiques sont des référentiels statiques non-sensibles.
"""
from core.routing import Request, Response
from sqlalchemy import select

from base.models.geo_model import (
    CountryModel,
    RegionModel,
    CityModel,
    GeographicZoneModel,
)


class GeoAPIController:

    # ─── Countries ─────────────────────────────────────────────────────────────

    @staticmethod
    async def countries(request: Request, response: Response):
        """
        GET /api/base/geo/countries
        Retourne la liste complète des pays.

        Query params optionnels :
            - search : filtre sur le nom ou le code ISO (insensible à la casse)
        """
        search = (request.query.get("search") or "").strip().lower()

        async with request.module.app.db.get_session() as session:
            stmt = select(CountryModel).order_by(CountryModel.name)
            if search:
                from sqlalchemy import or_, func
                stmt = stmt.where(
                    or_(
                        func.lower(CountryModel.name).contains(search),
                        func.lower(CountryModel.code_iso).contains(search),
                    )
                )
            result = await session.execute(stmt)
            countries = result.scalars().all()

        return response.render_json({
            "count": len(countries),
            "data": [c.to_dict() for c in countries],
        })

    # ─── Regions (filtrées par pays) ────────────────────────────────────────────

    @staticmethod
    async def regions(request: Request, response: Response):
        """
        GET /api/base/geo/countries/<country_id>/regions
        Retourne les régions d'un pays donné, triées par nom.

        Path param :
            country_id : Integer PK du pays
        """
        country_id = request.params.get("country_id")
        if not country_id:
            return response.render_json({"error": "country_id manquant"}, status_code=400)

        country_id = str(country_id).strip().upper()
        if len(country_id) != 3:
            return response.render_json({"error": "country_id doit être un code ISO de 3 caractères"}, status_code=400)

        async with request.module.app.db.get_session() as session:
            # Vérifier que le pays existe
            country_result = await session.execute(
                select(CountryModel).where(CountryModel.code_iso == country_id)
            )
            country = country_result.scalar_one_or_none()
            if country is None:
                return response.render_json(
                    {"error": f"Pays avec code={country_id} introuvable"},
                    status_code=404,
                )

            stmt = (
                select(RegionModel)
                .where(RegionModel.country_id == country_id)
                .order_by(RegionModel.name)
            )
            result = await session.execute(stmt)
            regions = result.scalars().all()

        return response.render_json({
            "country_id": country_id,
            "count": len(regions),
            "data": [r.to_dict() for r in regions],
        })

    # ─── Cities (filtrées par région) ───────────────────────────────────────────

    @staticmethod
    async def cities(request: Request, response: Response):
        """
        GET /api/base/geo/regions/<region_id>/cities
        Retourne les villes d'une région donnée, triées par nom.

        Path param :
            region_id : Integer PK de la région
        """
        region_id = request.params.get("region_id")
        if not region_id:
            return response.render_json({"error": "region_id manquant"}, status_code=400)

        async with request.module.app.db.get_session() as session:
            # Vérifier que la région existe
            region_result = await session.execute(
                select(RegionModel).where(RegionModel.id == region_id)
            )
            region = region_result.scalar_one_or_none()
            if region is None:
                return response.render_json(
                    {"error": f"Région avec id={region_id} introuvable"},
                    status_code=404,
                )

            stmt = (
                select(CityModel)
                .where(CityModel.region_id == region_id)
                .order_by(CityModel.name)
            )
            result = await session.execute(stmt)
            cities = result.scalars().all()

        return response.render_json({
            "region_id": region_id,
            "count": len(cities),
            "data": [c.to_dict() for c in cities],
        })

    # ─── Geographic Zones ──────────────────────────────────────────────────────

    @staticmethod
    async def zones(request: Request, response: Response):
        """
        GET /api/base/geo/zones
        Retourne toutes les zones commerciales avec leurs pays associés.
        """
        async with request.module.app.db.get_session() as session:
            result = await session.execute(
                select(GeographicZoneModel).order_by(GeographicZoneModel.name)
            )
            zones = result.scalars().all()

        return response.render_json({
            "count": len(zones),
            "data": [z.to_dict() for z in zones],
        })
