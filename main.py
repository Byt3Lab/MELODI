#!/usr/bin/env python3
import os
import sys

# Ensure local venv site-packages are always in sys.path even during auto-reload
_venv_site = os.path.join(os.path.dirname(os.path.abspath(__file__)), "venv", "lib", f"python{sys.version_info.major}.{sys.version_info.minor}", "site-packages")
if os.path.isdir(_venv_site) and _venv_site not in sys.path:
    sys.path.insert(0, _venv_site)

# Parse optional --mode argument before initializing Application
for idx, arg in enumerate(sys.argv):
    if arg in ("--mode", "-m") and idx + 1 < len(sys.argv):
        os.environ["MELODI_SERVER_MODE"] = sys.argv[idx + 1].strip().lower()
    elif arg.startswith("--mode="):
        os.environ["MELODI_SERVER_MODE"] = arg.split("=", 1)[1].strip().lower()

from sqlalchemy import false
from core import Application as Melodi
from core.utils import get_config, get_local_ip, get_os_type

app = Melodi()

host = os.environ.get("MELODI_HOST") or get_config("host", default="0.0.0.0")
port = os.environ.get("MELODI_PORT") or get_config("port", default=3000)
env = os.environ.get("MELODI_ENV") or get_config("env", default="dev")
raw_plateform = os.environ.get("MELODI_PLATFORM") or get_config("plateform", default=None)
plateform = raw_plateform if (raw_plateform and str(raw_plateform).strip() not in ("", "auto")) else get_os_type()
debug = False if env == "prod" else True

workers_cfg = os.environ.get("MELODI_WORKERS") or get_config("num_workers", default=1)
try:
    workers = int(str(workers_cfg).strip())
except (ValueError, TypeError):
    workers = 1

ws_port_env = os.environ.get("MELODI_WEBSOCKET_PORT") or os.environ.get("WEBSOCKET_PORT")
try:
    ws_port = int(ws_port_env) if ws_port_env else (int(port) + 2)
except (ValueError, TypeError):
    ws_port = int(port) + 2

app.running_port = int(port)
app.websocket_port = ws_port

app.running_config = {
    "host": host,
    "port": port,
    "websocket_port": ws_port,
    "env": env,
    "plateform": plateform,
    "debug": debug,
    "workers": workers
}

if __name__ == "__main__":
    print(f"[MELODI] Démarrage en mode : {getattr(app.config, 'SERVER_MODE', 'central').upper()}")
    print(f"Adresse IP locale: http://{get_local_ip()}:{port}")
    app.run(host=host, port=port, debug=debug)
else:
    app = app.get_server()
