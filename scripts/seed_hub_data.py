#!/usr/bin/env python3
import asyncio
import uuid
import json
from datetime import datetime

from core.application import Application
from modules.melodi_hub.models.models import (
    HubReleaseModel,
    HubModuleModel,
    HubModuleReleaseModel,
    HubModuleDependencyModel,
    HubBugReportModel,
    HubTestimonialModel
)

async def seed_data():
    app = Application()
    await app.test_database_connexion()

    print("🌱 Démarrage de l'injection de données fictives pour MELODI Hub...")


    async with app.db.get_session() as session:
        # 1. Clean existing Hub test data (optional or check existing)
        # 2. Add Core Releases
        releases_data = [
            {
                "release_id": str(uuid.uuid4()),
                "version": "1.0.0",
                "release_notes": "Version initiale stable de MELODI Core ERP avec support asynchrone Quart et PostgreSQL.",
                "download_url": "https://github.com/byt3lab/MELODI/releases/download/v1.0.0/melodi-core-v1.0.0.zip",
                "signature_hash": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                "logo_path": "/static_base_icons?name=layers&fill=%230b5ed7",
                "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "whatsapp_url": "https://chat.whatsapp.com/demo_melodi_core",
                "is_published": True
            },
            {
                "release_id": str(uuid.uuid4()),
                "version": "1.1.0",
                "release_notes": "Mise à jour majeure : amélioration du moteur de recherche, gestion optimisée du cache et nouveau thème admin.",
                "download_url": "https://github.com/byt3lab/MELODI/releases/download/v1.1.0/melodi-core-v1.1.0.zip",
                "signature_hash": "a591a6d40bf420404a011733cfb7b190d62c65bf0bcda32b57b277d9ad9f146e",
                "logo_path": "/static_base_icons?name=auto_awesome&fill=%230b5ed7",
                "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "whatsapp_url": "https://chat.whatsapp.com/demo_melodi_core",
                "is_published": True
            }
        ]

        for r_data in releases_data:
            stmt = await session.execute(
                __import__("sqlalchemy").select(HubReleaseModel).where(HubReleaseModel.version == r_data["version"])
            )
            if not stmt.scalar_one_or_none():
                rel = HubReleaseModel(**r_data)
                session.add(rel)

        # 3. Add Modules
        modules_data = [
            {
                "name": "MELODI Invoicing",
                "slug": "melodi_invoicing",
                "description": "Module de facturation complet : création de devis, factures récurrentes, factures d'acompte, relances automatiques et suivi des paiements.",
                "logo_path": "/static_base_icons?name=receipt_long&fill=%230b5ed7",
                "whatsapp_url": "https://chat.whatsapp.com/demo_invoicing",
                "versions": [
                    {
                        "version": "1.0.0",
                        "title": "Release Initiale Facturation",
                        "description": "Gestion des factures simples et devis PDF.",
                        "download_url": "https://hub.melodi.io/downloads/melodi_invoicing_v1.0.0.zip",
                        "signature_hash": "f1d2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2",
                        "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                        "is_published": True
                    },
                    {
                        "version": "1.2.0",
                        "title": "Release 1.2 - Export comptable & Relances",
                        "description": "Export FEC, relances par email et paiement Stripe natif.",
                        "download_url": "https://hub.melodi.io/downloads/melodi_invoicing_v1.2.0.zip",
                        "signature_hash": "c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1",
                        "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                        "is_published": True
                    }
                ]
            },
            {
                "name": "MELODI Treasury",
                "slug": "melodi_treasury",
                "description": "Gestion de trésorerie multi-comptes, rapprochement bancaire automatique, prévisions de cash-flow et suivi du BFR.",
                "logo_path": "/static_base_icons?name=account_balance&fill=%2310b981",
                "whatsapp_url": "https://chat.whatsapp.com/demo_treasury",
                "versions": [
                    {
                        "version": "1.0.0",
                        "title": "Release Initiale Trésorerie",
                        "description": "Tableau de bord de trésorerie et suivi des flux entrants/sortants.",
                        "download_url": "https://hub.melodi.io/downloads/melodi_treasury_v1.0.0.zip",
                        "signature_hash": "b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3",
                        "is_published": True
                    }
                ]
            },
            {
                "name": "MELODI Stock & Inventory",
                "slug": "melodi_stock",
                "description": "Gestion logistique et stocks multi-entrepôts, suivi des numéros de série/lots, inventaires et réapprovisionnements automatisés.",
                "logo_path": "/static_base_icons?name=inventory_2&fill=%23f59e0b",
                "whatsapp_url": "https://chat.whatsapp.com/demo_stock",
                "versions": [
                    {
                        "version": "1.5.0",
                        "title": "Release 1.5 - Multi-Entrepôts & Lots",
                        "description": "Support complet des codes-barres et transferts d'un site à un autre.",
                        "download_url": "https://hub.melodi.io/downloads/melodi_stock_v1.5.0.zip",
                        "signature_hash": "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2",
                        "is_published": True
                    }
                ]
            },
            {
                "name": "MELODI CRM",
                "slug": "melodi_crm",
                "description": "Gestion de la relation client, pipeline de vente Kanban, suivi des opportunités, rendez-vous et historisation des échanges.",
                "logo_path": "/static_base_icons?name=groups&fill=%238b5cf6",
                "whatsapp_url": "https://chat.whatsapp.com/demo_crm",
                "versions": [
                    {
                        "version": "1.0.0",
                        "title": "Release Initiale CRM",
                        "description": "Pipeline commercial Kanban et fiches contacts enrichies.",
                        "download_url": "https://hub.melodi.io/downloads/melodi_crm_v1.0.0.zip",
                        "signature_hash": "d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5",
                        "is_published": True
                    }
                ]
            },
            {
                "name": "MELODI HR & Payroll",
                "slug": "melodi_hr",
                "description": "Gestion des ressources humaines, bulletins de paie, gestion des congés et des fiches de temps (Timesheets).",
                "logo_path": "/static_base_icons?name=badge&fill=%23ec4899",
                "whatsapp_url": "https://chat.whatsapp.com/demo_hr",
                "versions": [
                    {
                        "version": "1.0.0",
                        "title": "Release Initiale RH",
                        "description": "Gestion du personnel et demandes de congés.",
                        "download_url": "https://hub.melodi.io/downloads/melodi_hr_v1.0.0.zip",
                        "signature_hash": "e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6",
                        "is_published": True
                    }
                ]
            }
        ]

        created_modules = {}

        for m_info in modules_data:
            stmt = await session.execute(
                __import__("sqlalchemy").select(HubModuleModel).where(HubModuleModel.slug == m_info["slug"])
            )
            mod = stmt.scalar_one_or_none()
            if not mod:
                mod = HubModuleModel(
                    module_id=str(uuid.uuid4()),
                    name=m_info["name"],
                    slug=m_info["slug"],
                    description=m_info["description"],
                    logo_path=m_info["logo_path"],
                    whatsapp_url=m_info["whatsapp_url"]
                )
                session.add(mod)
                await session.flush()
            created_modules[m_info["slug"]] = mod

            # Add module releases
            for v_info in m_info["versions"]:
                stmt_v = await session.execute(
                    __import__("sqlalchemy").select(HubModuleReleaseModel).where(
                        HubModuleReleaseModel.module_id == mod.module_id,
                        HubModuleReleaseModel.version == v_info["version"]
                    )
                )
                if not stmt_v.scalar_one_or_none():
                    rel = HubModuleReleaseModel(
                        release_id=str(uuid.uuid4()),
                        module_id=mod.module_id,
                        version=v_info["version"],
                        title=v_info["title"],
                        description=v_info["description"],
                        download_url=v_info["download_url"],
                        signature_hash=v_info["signature_hash"],
                        video_url=v_info.get("video_url"),
                        is_published=v_info["is_published"]
                    )
                    session.add(rel)

        await session.flush()

        # 4. Add Module Dependencies
        # melodi_invoicing requires melodi_treasury (required, min 1.0.0)
        # melodi_treasury optionally depends on melodi_crm (optional, min 1.0.0)
        # melodi_hr requires melodi_invoicing (required, min 1.2.0)
        dependencies_data = [
            {
                "module_slug": "melodi_invoicing",
                "dependent_slug": "melodi_treasury",
                "is_required": True,
                "min_version": "1.0.0",
                "max_version": None
            },
            {
                "module_slug": "melodi_treasury",
                "dependent_slug": "melodi_crm",
                "is_required": False,
                "min_version": "1.0.0",
                "max_version": "2.0.0"
            },
            {
                "module_slug": "melodi_hr",
                "dependent_slug": "melodi_invoicing",
                "is_required": True,
                "min_version": "1.2.0",
                "max_version": None
            }
        ]

        for dep_info in dependencies_data:
            mod_src = created_modules.get(dep_info["module_slug"])
            mod_tgt = created_modules.get(dep_info["dependent_slug"])
            if mod_src and mod_tgt:
                stmt_dep = await session.execute(
                    __import__("sqlalchemy").select(HubModuleDependencyModel).where(
                        HubModuleDependencyModel.module_id == mod_src.module_id,
                        HubModuleDependencyModel.dependent_module_id == mod_tgt.module_id
                    )
                )
                if not stmt_dep.scalar_one_or_none():
                    dep = HubModuleDependencyModel(
                        dependency_id=str(uuid.uuid4()),
                        module_id=mod_src.module_id,
                        dependent_module_id=mod_tgt.module_id,
                        is_required=dep_info["is_required"],
                        min_version=dep_info["min_version"],
                        max_version=dep_info["max_version"]
                    )
                    session.add(dep)

        # 5. Add Bug Reports
        bugs_data = [
            {
                "bug_id": str(uuid.uuid4()),
                "module_slug": "melodi_invoicing",
                "title": "Erreur d'encodage UTF-8 lors de la génération PDF du devis",
                "description": "Les caractères spéciaux (accents) apparaissent sous forme de symboles incorrects dans le fichier PDF exporté.",
                "log_extract": "UnicodeEncodeError: 'latin-1' codec can't encode character '\\u20ac' in position 42",
                "contact_email": "support@entreprise-demo.com",
                "status": "open"
            },
            {
                "bug_id": str(uuid.uuid4()),
                "module_slug": "melodi_treasury",
                "title": "Lenteur lors du traitement du fichier de relevé bancaire (OFX)",
                "description": "Le traitement d'un fichier OFX de plus de 500 transactions prend plus de 15 secondes.",
                "log_extract": "WARNING core.db: Slow query execution on batch_insert_statements (15200ms)",
                "contact_email": "compta@fintech-solutions.fr",
                "status": "in_progress"
            },
            {
                "bug_id": str(uuid.uuid4()),
                "module_slug": "melodi_stock",
                "title": "Correction du calcul du stock réservé pour les commandes en attente",
                "description": "Résolu dans la version v1.5.0 : le stock réservé était comptabilisé deux fois.",
                "log_extract": "FIXED: Inventory double-count bug resolved in release 1.5.0",
                "contact_email": "logistique@logipro.com",
                "status": "closed"
            }
        ]

        for b_data in bugs_data:
            stmt_b = await session.execute(
                __import__("sqlalchemy").select(HubBugReportModel).where(HubBugReportModel.title == b_data["title"])
            )
            if not stmt_b.scalar_one_or_none():
                session.add(HubBugReportModel(**b_data))

        # 6. Add Testimonials
        testimonials_data = [
            {
                "testimonial_id": str(uuid.uuid4()),
                "author_name": "Jean Dupont",
                "author_role": "Directeur Général",
                "author_company": "TechInnov SAS",
                "content": "MELODI Hub est une vraie révolution pour notre SI. L'installation des modules se fait en 1 clic et la légèreté globale de la plateforme en Python Quart est remarquable !",
                "rating": 5,
                "module_id": None,
                "status": "approved"
            },
            {
                "testimonial_id": str(uuid.uuid4()),
                "author_name": "Sophie Martin",
                "author_role": "Responsable Comptable",
                "author_company": "Cabinet Martin & Associés",
                "content": "Le module Facturation (MELODI Invoicing) nous a fait gagner près de 10h par semaine. Les relances automatiques et l'export comptable sont parfaits.",
                "rating": 5,
                "module_id": created_modules["melodi_invoicing"].module_id if "melodi_invoicing" in created_modules else None,
                "status": "approved"
            },
            {
                "testimonial_id": str(uuid.uuid4()),
                "author_name": "Marc Antoine",
                "author_role": "Directeur Financier",
                "author_company": "Global Logistics France",
                "content": "Un suivi de trésorerie clair et sans fioritures. Nous avons une vision nette de nos flux de caisse en temps réel.",
                "rating": 4,
                "module_id": created_modules["melodi_treasury"].module_id if "melodi_treasury" in created_modules else None,
                "status": "approved"
            }
        ]

        for t_data in testimonials_data:
            stmt_t = await session.execute(
                __import__("sqlalchemy").select(HubTestimonialModel).where(HubTestimonialModel.author_name == t_data["author_name"])
            )
            if not stmt_t.scalar_one_or_none():
                session.add(HubTestimonialModel(**t_data))

        await session.commit()
        print("✅ Injection réussie de toutes les données fictives pour MELODI Hub !")

if __name__ == "__main__":
    asyncio.run(seed_data())
