#!/usr/bin/env python3
"""
scripts/migration_geo.py
=========================
Script de migration autonome pour la structure géographique normalisée.

Usage :
    cd /chemin/vers/MELODI
    python scripts/migration_geo.py [--rollback]

Ce script est idempotent : il peut être relancé sans risque sur une base
déjà migrée (utilise IF NOT EXISTS / IF EXISTS pour chaque opération).

Il NE dépend PAS de la configuration Alembic globale et lit directement
la connexion depuis config/db_conf.json.

Options :
    --rollback    Annule les changements (DROP des nouvelles tables et
                  colonnes). ATTENTION : perte de données irréversible.
"""
import asyncio
import json
import os
import sys
import argparse
from pathlib import Path

# ─── Résolution de chemin ─────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DB_CONF_PATH = ROOT / "config" / "db_conf.json"


def load_db_url() -> str:
    """Lit la DSN PostgreSQL depuis config/db_conf.json."""
    if not DB_CONF_PATH.exists():
        raise FileNotFoundError(f"Fichier de configuration introuvable : {DB_CONF_PATH}")

    with open(DB_CONF_PATH, "r", encoding="utf-8") as f:
        conf = json.load(f)

    host     = conf.get("db_host", "localhost")
    port     = conf.get("db_port", 5432)
    database = conf.get("db_name")
    user     = conf.get("db_user")
    password = conf.get("db_password", "")

    if not all([database, user]):
        raise ValueError("Configuration DB incomplète (database/user manquant).")

    return f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{database}"


# ─── Table names (même préfixe que BaseTables) ───────────────────────────────
PREFIX = "ml_base_"

T_COUNTRIES    = f"{PREFIX}geo_countries"
T_REGIONS      = f"{PREFIX}geo_regions"
T_CITIES       = f"{PREFIX}geo_cities"
T_ZONES        = f"{PREFIX}geo_zones"
T_ZONE_COUNTRY = f"{PREFIX}geo_zone_country_rel"
T_BRANCHES     = f"{PREFIX}company_branches"
T_CONTACTS     = f"{PREFIX}contacts"
T_CURRENCIES   = f"{PREFIX}currencies"


# ─── Migration Forward ────────────────────────────────────────────────────────
FORWARD_STATEMENTS = [

    # 1. Table countries
    f"""
    CREATE TABLE IF NOT EXISTS {T_COUNTRIES} (
        id                    SERIAL PRIMARY KEY,
        name                  VARCHAR(100) NOT NULL UNIQUE,
        code_iso              VARCHAR(3)   NOT NULL UNIQUE,
        default_currency_code VARCHAR(3)   REFERENCES {T_CURRENCIES}(code) ON DELETE SET NULL
    );
    """,
    f"CREATE INDEX IF NOT EXISTS idx_country_name     ON {T_COUNTRIES}(name);",
    f"CREATE INDEX IF NOT EXISTS idx_country_code_iso ON {T_COUNTRIES}(code_iso);",

    # 2. Table regions
    f"""
    CREATE TABLE IF NOT EXISTS {T_REGIONS} (
        id         VARCHAR(100) PRIMARY KEY,
        country_id INTEGER NOT NULL REFERENCES {T_COUNTRIES}(id) ON DELETE CASCADE,
        name       VARCHAR(100) NOT NULL,
        CONSTRAINT uq_region_country_name UNIQUE (country_id, name)
    );
    """,
    f"CREATE INDEX IF NOT EXISTS idx_region_country_id ON {T_REGIONS}(country_id);",

    # 3. Table cities
    f"""
    CREATE TABLE IF NOT EXISTS {T_CITIES} (
        id          VARCHAR(100) PRIMARY KEY,
        region_id   VARCHAR(100) NOT NULL REFERENCES {T_REGIONS}(id) ON DELETE CASCADE,
        name        VARCHAR(100) NOT NULL,
        postal_code VARCHAR(20),
        CONSTRAINT uq_city_region_name UNIQUE (region_id, name)
    );
    """,
    f"CREATE INDEX IF NOT EXISTS idx_city_region_id ON {T_CITIES}(region_id);",

    # 4. Table geographic zones
    f"""
    CREATE TABLE IF NOT EXISTS {T_ZONES} (
        id          SERIAL PRIMARY KEY,
        name        VARCHAR(100) NOT NULL UNIQUE,
        description TEXT
    );
    """,
    f"CREATE INDEX IF NOT EXISTS idx_zone_name ON {T_ZONES}(name);",

    # 5. Table de liaison zone ↔ country (M2M)
    f"""
    CREATE TABLE IF NOT EXISTS {T_ZONE_COUNTRY} (
        zone_id    INTEGER NOT NULL REFERENCES {T_ZONES}(id)    ON DELETE CASCADE,
        country_id INTEGER NOT NULL REFERENCES {T_COUNTRIES}(id) ON DELETE CASCADE,
        PRIMARY KEY (zone_id, country_id)
    );
    """,

    # 6. Nouvelles colonnes sur branch (nullable pour backward compat)
    f"ALTER TABLE {T_BRANCHES} ADD COLUMN IF NOT EXISTS city_id VARCHAR(100);",
    f"ALTER TABLE {T_BRANCHES} ADD COLUMN IF NOT EXISTS zone_id INTEGER;",

    # 7. Nouvelles colonnes sur contact (structure hybride)
    f"ALTER TABLE {T_CONTACTS} ADD COLUMN IF NOT EXISTS country_id             INTEGER;",
    f"ALTER TABLE {T_CONTACTS} ADD COLUMN IF NOT EXISTS region_id              VARCHAR(100);",
    f"ALTER TABLE {T_CONTACTS} ADD COLUMN IF NOT EXISTS city_id                VARCHAR(100);",
    f"ALTER TABLE {T_CONTACTS} ADD COLUMN IF NOT EXISTS street_address         VARCHAR(255);",
    f"ALTER TABLE {T_CONTACTS} ADD COLUMN IF NOT EXISTS free_text_city         VARCHAR(100);",
    f"ALTER TABLE {T_CONTACTS} ADD COLUMN IF NOT EXISTS free_text_state_province VARCHAR(100);",
]

# FK constraints — séparés car ils peuvent échouer si déjà existants
FK_STATEMENTS = [
    # Branch FKs
    (
        f"ALTER TABLE {T_BRANCHES} ADD CONSTRAINT fk_branch_city_id "
        f"FOREIGN KEY (city_id) REFERENCES {T_CITIES}(id) ON DELETE SET NULL;"
    ),
    (
        f"ALTER TABLE {T_BRANCHES} ADD CONSTRAINT fk_branch_zone_id "
        f"FOREIGN KEY (zone_id) REFERENCES {T_ZONES}(id) ON DELETE SET NULL;"
    ),
    # Contact FKs
    (
        f"ALTER TABLE {T_CONTACTS} ADD CONSTRAINT fk_contact_country_id "
        f"FOREIGN KEY (country_id) REFERENCES {T_COUNTRIES}(id) ON DELETE SET NULL;"
    ),
    (
        f"ALTER TABLE {T_CONTACTS} ADD CONSTRAINT fk_contact_region_id "
        f"FOREIGN KEY (region_id) REFERENCES {T_REGIONS}(id) ON DELETE SET NULL;"
    ),
    (
        f"ALTER TABLE {T_CONTACTS} ADD CONSTRAINT fk_contact_city_id "
        f"FOREIGN KEY (city_id) REFERENCES {T_CITIES}(id) ON DELETE SET NULL;"
    ),
]

# Index sur les nouvelles colonnes FK des tables existantes
INDEX_STATEMENTS = [
    f"CREATE INDEX IF NOT EXISTS idx_branch_city_id ON {T_BRANCHES}(city_id);",
    f"CREATE INDEX IF NOT EXISTS idx_branch_zone_id ON {T_BRANCHES}(zone_id);",
    f"CREATE INDEX IF NOT EXISTS idx_contact_country_id ON {T_CONTACTS}(country_id);",
    f"CREATE INDEX IF NOT EXISTS idx_contact_region_id  ON {T_CONTACTS}(region_id);",
    f"CREATE INDEX IF NOT EXISTS idx_contact_city_id    ON {T_CONTACTS}(city_id);",
]


# ─── Migration Rollback ───────────────────────────────────────────────────────
ROLLBACK_STATEMENTS = [
    # Supprimer les colonnes des tables existantes
    f"ALTER TABLE {T_CONTACTS} DROP COLUMN IF EXISTS free_text_state_province;",
    f"ALTER TABLE {T_CONTACTS} DROP COLUMN IF EXISTS free_text_city;",
    f"ALTER TABLE {T_CONTACTS} DROP COLUMN IF EXISTS street_address;",
    f"ALTER TABLE {T_CONTACTS} DROP COLUMN IF EXISTS city_id;",
    f"ALTER TABLE {T_CONTACTS} DROP COLUMN IF EXISTS region_id;",
    f"ALTER TABLE {T_CONTACTS} DROP COLUMN IF EXISTS country_id;",
    f"ALTER TABLE {T_BRANCHES} DROP COLUMN IF EXISTS zone_id;",
    f"ALTER TABLE {T_BRANCHES} DROP COLUMN IF EXISTS city_id;",
    # Supprimer les tables geo (ordre inverse pour respecter les FK)
    f"DROP TABLE IF EXISTS {T_ZONE_COUNTRY} CASCADE;",
    f"DROP TABLE IF EXISTS {T_ZONES}        CASCADE;",
    f"DROP TABLE IF EXISTS {T_CITIES}       CASCADE;",
    f"DROP TABLE IF EXISTS {T_REGIONS}      CASCADE;",
    f"DROP TABLE IF EXISTS {T_COUNTRIES}    CASCADE;",
]


# ─── Runner ───────────────────────────────────────────────────────────────────
async def run_migration(db_url: str, rollback: bool = False) -> None:
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy import text

    print(f"\n{'='*60}")
    print(f"  MELODI — Migration Géographique {'(ROLLBACK)' if rollback else '(FORWARD)'}")
    print(f"{'='*60}\n")

    engine = create_async_engine(db_url, echo=False)

    statements = ROLLBACK_STATEMENTS if rollback else (
        FORWARD_STATEMENTS + INDEX_STATEMENTS
    )
    fk_stmts = [] if rollback else FK_STATEMENTS

    async with engine.begin() as conn:
        for stmt in statements:
            stmt = stmt.strip()
            if not stmt:
                continue
            try:
                await conn.execute(text(stmt))
                label = stmt.split("\n")[0][:72].strip()
                print(f"  ✔  {label}")
            except Exception as e:
                print(f"  ✘  ERREUR : {e}")
                raise

    # FK constraints dans des transactions séparées (idempotent)
    if fk_stmts:
        print("\n  Ajout des contraintes FK (tolérant aux doublons)...")
        for fk_stmt in fk_stmts:
            async with engine.begin() as conn:
                try:
                    await conn.execute(text(fk_stmt))
                    label = fk_stmt[:72].strip()
                    print(f"  ✔  {label}")
                except Exception as e:
                    msg = str(e).lower()
                    if "already exists" in msg or "duplicate" in msg:
                        print(f"  ⚠  Contrainte déjà existante (ignorée) : {fk_stmt[:60]}...")
                    else:
                        print(f"  ✘  ERREUR FK inattendue : {e}")

    await engine.dispose()
    print(f"\n{'='*60}")
    print(f"  Migration terminée avec succès.")
    print(f"{'='*60}\n")


# ─── Entrypoint ───────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Migration de la structure géographique MELODI ERP"
    )
    parser.add_argument(
        "--rollback",
        action="store_true",
        help="Annule la migration (DROP des tables et colonnes geo). IRREVERSIBLE.",
    )
    args = parser.parse_args()

    if args.rollback:
        confirm = input(
            "\n⚠️  ATTENTION : Le rollback supprime les données géographiques "
            "de façon IRREVERSIBLE.\n   Tapez 'CONFIRMER' pour continuer : "
        )
        if confirm.strip() != "CONFIRMER":
            print("Annulé.")
            sys.exit(0)

    try:
        db_url = load_db_url()
    except (FileNotFoundError, ValueError) as e:
        print(f"\n✘  Erreur de configuration : {e}")
        sys.exit(1)

    asyncio.run(run_migration(db_url, rollback=args.rollback))


if __name__ == "__main__":
    main()
