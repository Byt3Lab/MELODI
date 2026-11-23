#!/usr/bin/env python3
"""
MELODI ERP - Lanceur Serveur Central (Cloud / Master)
Démarre MELODI en mode Serveur Central avec PostgreSQL et l'ensemble des modules d'administration.
"""
import os
import sys
from pathlib import Path

# Définir explicitement le mode de serveur Central
os.environ["MELODI_SERVER_MODE"] = "central"

# Répertoire racine du projet
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Assurer l'accès au venv
_venv_site = PROJECT_ROOT / "venv" / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "site-packages"
if _venv_site.is_dir() and str(_venv_site) not in sys.path:
    sys.path.insert(0, str(_venv_site))

if __name__ == "__main__":
    from core import Application as Melodi
    from core.utils import get_config, get_local_ip, get_os_type

    app = Melodi()
    host = os.environ.get("MELODI_HOST") or get_config("host", default="0.0.0.0")
    port = int(os.environ.get("MELODI_PORT") or get_config("port", default=3000))
    env = os.environ.get("MELODI_ENV") or get_config("env", default="dev")
    raw_plateform = os.environ.get("MELODI_PLATFORM") or get_config("plateform", default=None)
    plateform = raw_plateform if (raw_plateform and str(raw_plateform).strip() not in ("", "auto")) else get_os_type()
    debug = False if env == "prod" else True

    ws_port_env = os.environ.get("MELODI_WEBSOCKET_PORT") or os.environ.get("WEBSOCKET_PORT")
    try:
        ws_port = int(ws_port_env) if ws_port_env else (int(port) + 2)
    except (ValueError, TypeError):
        ws_port = int(port) + 2

    app.running_port = int(port)
    app.websocket_port = ws_port
    app.running_config = {
        "host": host,
        "port": int(port),
        "websocket_port": ws_port,
        "env": env,
        "plateform": plateform,
        "debug": debug,
        "workers": 1,
    }

    print("=" * 60)
    print("🚀  MELODI ERP - LANCEUR SERVEUR CENTRAL (Master/Cloud)")
    print(f"📦  Base de données : PostgreSQL")
    print(f"🌐  Mode d'exécution : {app.config.SERVER_MODE.upper()}")
    print(f"📍  Adresse locale   : http://{get_local_ip()}:{port}")
    print("=" * 60)

    app.run(host=host, port=port, debug=debug)
