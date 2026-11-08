# 🛠️ Chapitre 4 : Guide de Création de Module Pas-à-Pas

> **Objectif d'apprentissage :** Construire de zéro un module métier complet et prêt pour la production selon les standards industriels de MELODI ERP. Nous développerons ensemble le module **`fleet` (Gestion de Flotte Automobile)**.

---

## 🎯 Spécification du Module "Fleet"

Notre module doit permettre à une entreprise de :
1. Enregistrer des véhicules (plaque d'immatriculation, marque, modèle, kilométrage).
2. Assigner un véhicule à un conducteur (qui est un contact de `base_contacts`).
3. Exposer une API REST JSON pour les applications mobiles des chauffeurs.
4. Fournir une interface d'administration avec tableau de bord et composants Design System.
5. Être intégralement bilingue Français / Anglais avec variables de contexte dynamiques (`[variable]`).

---

## 📁 1. Arborescence du Module

Créez le répertoire dans `modules/fleet/` avec la structure standard :

```text
modules/fleet/
├── infos.json
├── config.py
├── module.py
├── models/
│   ├── __init__.py
│   └── vehicle_model.py
├── services/
│   ├── __init__.py
│   └── vehicle_service.py
├── controllers/
│   ├── __init__.py
│   ├── web.py
│   └── api.py
├── langs/
│   ├── fr/
│   │   ├── infos.json
│   │   └── messages.json
│   └── en/
│       ├── infos.json
│       └── messages.json
└── templates/
    └── vehicles_list.html
```

---

## 📝 2. Métadonnées : `infos.json`

Le fichier [infos.json](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules/fleet/infos.json) déclare l'identité du module et ses dépendances :

```json
{
  "name": "fleet",
  "title": "MELODI Fleet",
  "version": "1.0.0",
  "description": "Gestion de la flotte automobile et suivi des chauffeurs.",
  "author": "Votre Entreprise",
  "icon": "bi-truck",
  "depends": [
    "base"
  ]
}
```

---

## ⚙️ 3. Configuration et Préfixe SQL : `config.py`

Chaque module possède son propre préfixe de table ([config.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules/fleet/config.py)) :

```python
from core import get_prefix_table
from core.db.base_module_tables import BaseModuleTables

MODULE_NAME = "fleet"
PREFIX_TABLE = get_prefix_table(MODULE_NAME) # "fleet_"

class FleetTables(BaseModuleTables):
    VEHICLES = f"{PREFIX_TABLE}vehicles"
    MAINTENANCE = f"{PREFIX_TABLE}maintenance"
```

---

## 🗄️ 4. Modèle de Données : `models/vehicle_model.py`

Modélisation avec SQLAlchemy déclaratif ([models/vehicle_model.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules/fleet/models/vehicle_model.py)) :

```python
from sqlalchemy import Column, String, Integer, Float, DateTime
from datetime import datetime
from core.orm import Base
from modules.fleet.config import FleetTables

class VehicleModel(Base):
    __tablename__ = FleetTables.VEHICLES

    id = Column(Integer, primary_key=True, autoincrement=True)
    license_plate = Column(String(50), unique=True, nullable=False)
    brand = Column(String(100), nullable=False)
    model = Column(String(100), nullable=False)
    mileage = Column(Float, default=0.0)
    status = Column(String(50), default="active") # active, maintenance, inactive
    
    # IDENTIFIANT LOGIQUE vers base_contacts (PAS DE FOREIGN KEY SQL PHYSIQUE !)
    driver_id = Column(Integer, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
```

---

## 🧠 5. Service Métier Découplé : `services/vehicle_service.py`

Toute la logique métier doit résider dans un service, **jamais dans les contrôleurs** ([services/vehicle_service.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules/fleet/services/vehicle_service.py)) :

```python
from sqlalchemy import select
from modules.fleet.models.vehicle_model import VehicleModel

class VehicleService:
    def __init__(self, app):
        self.app = app

    async def get_all_vehicles(self):
        async with self.app.db.get_session() as session:
            result = await session.execute(select(VehicleModel))
            return result.scalars().all()

    async def create_vehicle(self, license_plate: str, brand: str, model: str, driver_id: int | None = None):
        # 1. Validation métier
        async with self.app.db.get_session() as session:
            existing = await session.execute(
                select(VehicleModel).where(VehicleModel.license_plate == license_plate)
            )
            if existing.scalar_one_or_none():
                raise ValueError(f"Le véhicule {license_plate} existe déjà.")

            vehicle = VehicleModel(
                license_plate=license_plate,
                brand=brand,
                model=model,
                driver_id=driver_id
            )
            session.add(vehicle)
            await session.commit()
            await session.refresh(vehicle)

            # 2. Déclenchement du Hook de cycle de vie après création
            await self.app.hook_manager.trigger("fleet.vehicle.after_create", vehicle)
            return vehicle
```

---

## 🌐 6. Contrôleur API REST (API-First) : `controllers/api.py`

Exposition des capacités pour mobiles et microservices ([controllers/api.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules/fleet/controllers/api.py)) :

```python
from core.routing import Request, Response
from modules.fleet.services.vehicle_service import VehicleService

class FleetAPIController:
    @staticmethod
    async def list_vehicles(request: Request, response: Response):
        service = VehicleService(request.app)
        vehicles = await service.get_all_vehicles()
        data = [
            {
                "id": v.id,
                "plate": v.license_plate,
                "brand": v.brand,
                "model": v.model,
                "mileage": v.mileage,
                "driver_id": v.driver_id
            }
            for v in vehicles
        ]
        return response.json({"success": True, "data": data})

    @staticmethod
    async def create_vehicle(request: Request, response: Response):
        payload = await request.json()
        service = VehicleService(request.app)
        try:
            vehicle = await service.create_vehicle(
                license_plate=payload.get("plate"),
                brand=payload.get("brand"),
                model=payload.get("model"),
                driver_id=payload.get("driver_id")
            )
            return response.json({"success": True, "data": {"id": vehicle.id}}, status=201)
        except Exception as e:
            return response.json({"success": False, "error": {"message": str(e)}}, status=400)
```

---

## 🖥️ 7. Contrôleur Web, Architectures de Pages (SPA / MPA) & Design System (`ds_*`)

Dans MELODI ERP, vous pouvez construire vos écrans selon **4 architectures complémentaires** en utilisant systématiquement les composants du Design System (`ds_*`) :
1. **Mode SPA (Standard par défaut)** : 1 route de coquille (`0 requête SQL`) + `MelodiRouter` (`hash`) + `MelodiStore` + composants `{{ ds_*() }}` dans les `<template id="tpl-...">`.
2. **Mode Hybride MPA + Multi-SPA** : pour les grands modules multi-domaines ou multi-rôles (1 SPA par domaine métier + pages MPA annexes, partageant la même API REST).
3. **Mode MPA + Réactivité locale** : page serveur enrichie d'un îlot `createApp` MelodiJS local (sans routeur client).
4. **Mode MPA pur** : rendu serveur direct via un arbre Python `ds_*` (`children=[...]`) ou un template Jinja2.

### Option A — Standard SPA (Coquille serveur + `ds_*` + MelodiJS)
```python
# controllers/web.py
from core.routing import Request, Response
from core.page_builder import Page, Component
from base.components import admin_layout

class FleetWebController:
    @staticmethod
    async def index(request: Request, response: Response):
        shell = Component(module_name="fleet", name="fleet_shell", context={})
        shell.add_template("spa/fleet_shell.html")
        page = Page(request.module.t("fleet_title", default="Gestion de Flotte"), admin_layout(shell))
        return await response.render_page(page)
```

Dans `templates/spa/fleet_shell.html`, appelez directement les composants `ds_*` dans vos `<template id="tpl-...">` :
```html
<div id="fleet-app"></div>

<template id="tpl-fleet-list">
  <div>
    {{ ds_page_header(
        title=t('fleet_title', 'Gestion de Flotte'),
        subtitle=t('fleet_subtitle', 'Suivi de vos véhicules d\'entreprise'),
        icon='directions_car',
        actions=[
          ds_button(label=t('fleet_add', 'Nouveau Véhicule'), variant='primary', icon='add', extra_attrs='@click="goToNew"')
        ]
    ) }}

    <div class="row g-3 mb-4">
      <div class="col-md-4">
        {{ ds_stat_card(title=t('fleet_total', 'Total Véhicules'), value='[[ vehicles.length ]]', icon='local_shipping', color='primary') }}
      </div>
    </div>
  </div>
</template>
```

### Option B — Mode MPA déclaratif en arbre Python (`children=[...]`)
```python
from core.routing import Request, Response
from core.page_builder import Page
from base.components import admin_layout, ds_container, ds_page_header, ds_card, ds_data_table, ds_button
from modules.fleet.services.vehicle_service import VehicleService

class FleetMPAWebController:
    @staticmethod
    async def print_summary(request: Request, response: Response):
        service = VehicleService(request.app)
        vehicles = await service.get_all_vehicles()
        t = request.module.t

        content = ds_container(
            fluid=True,
            children=[
                ds_page_header(
                    title=t("fleet_title", default="Gestion de Flotte"),
                    subtitle=t("fleet_subtitle", default="Suivi de vos véhicules d'entreprise"),
                    icon="directions_car",
                    actions=[ds_button(label="Ajouter", variant="primary", icon="add", href="/admin/fleet#/new")]
                ),
                ds_card(
                    title=t("vehicles_list", default="Liste des véhicules"),
                    children=[
                        ds_data_table(
                            columns=[
                                {"key": "plate", "label": "Immatriculation"},
                                {"key": "model", "label": "Modèle"},
                                {"key": "mileage", "label": "Kilométrage"},
                                {"key": "status", "label": "Statut"},
                            ],
                            rows=[
                                {
                                    "plate": v.license_plate,
                                    "model": f"{v.brand} {v.model}",
                                    "mileage": f"{v.mileage} km",
                                    "status": v.status,
                                }
                                for v in vehicles
                            ],
                        )
                    ],
                ),
            ],
        )

        page = Page(t("fleet_title", default="Gestion de Flotte"), admin_layout(content))
        return await response.render_page(page)
```

---

## 🌍 8. Internationalisation (i18n)

### Pack Français : `langs/fr/messages.json`
```json
{
  "fleet_title": "Gestion de Flotte",
  "fleet_subtitle": "Suivi de vos véhicules d'entreprise",
  "vehicles_list": "Liste des véhicules",
  "vehicle_assigned": "Le véhicule [plate] a été assigné au chauffeur [driver]."
}
```

### Pack Anglais : `langs/en/messages.json`
```json
{
  "fleet_title": "Fleet Management",
  "fleet_subtitle": "Corporate vehicle tracking",
  "vehicles_list": "Vehicles List",
  "vehicle_assigned": "To [driver], vehicle [plate] was successfully assigned."
}
```

---

## 🚀 9. Le Point d'Entrée : `module.py`

Le point d'ancrage qui assemble l'ensemble dans l'ERP ([module.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/modules/fleet/module.py)) :

```python
from core.module import ApplicationModule, Permission
from modules.fleet.models.vehicle_model import VehicleModel
from modules.fleet.controllers.web import FleetWebController
from modules.fleet.controllers.api import FleetAPIController

class Fleet(ApplicationModule):
    def _get_permissions(self):
        return [
            Permission(self, "vehicles:read", "Consulter les véhicules"),
            Permission(self, "vehicles:write", "Gérer et créer des véhicules")
        ]

    async def run_dev_migrations(self):
        # Création idempotente de la table SQL
        await self.app.db.create_all([VehicleModel])

    async def register_routes(self):
        # 1. Routes d'Administration Web (/admin/fleet/...)
        self.admin_router.add_route("/fleet", FleetWebController.index, methods=["GET"])

        # 2. Routes API REST (/api/fleet/...)
        self.api_router.add_route("/fleet/vehicles", FleetAPIController.list_vehicles, methods=["GET"])
        self.api_router.add_route("/fleet/vehicles", FleetAPIController.create_vehicle, methods=["POST"])

    async def register_navigation(self):
        # Enregistrement dans le menu latéral d'administration
        self.admin_dispatcher.add_menu_item(
            module="fleet",
            label=self.t("fleet_title", default="Flotte"),
            icon="bi-truck",
            url="/admin/fleet",
            permission=f"{self.dirname}.vehicles:read"
        )
```

---

## 🧭 Prochaine Étape

Votre module est opérationnel ! Découvrez maintenant comment le faire collaborer proprement avec les autres modules sans jamais casser la base de données :  
👉 **[Chapitre 5 : Communication Inter-Modules & Découplage](05_inter_module_communication.md)**
