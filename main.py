#!/usr/bin/env python3
import os

from sqlalchemy import false
from core import Application as Melodi
from core.utils import get_config, get_local_ip, get_os_type

app = Melodi()

host = get_config("host", default="0.0.0.0")
port = get_config("port", default=3000)
env = get_config("env", default="dev")
plateform = get_config("plateform", default=get_os_type())
debug = False if env == "prod" else True

workers_cfg = get_config("num_workers", default=1)
try:
    workers = int(str(workers_cfg).strip())
except (ValueError, TypeError):
    workers = 1

app.running_config = {
    "host": host,
    "port": port,
    "env": env,
    "plateform": plateform,
    "debug": debug,
    "workers": workers
}

if __name__ == "__main__":
    print(f"Adresse IP locale: http://{get_local_ip()}:{port}")
    app.run(host=host, port=port, debug=debug)
else:
    app = app.get_server()
