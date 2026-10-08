#!/usr/bin/env python3
import os
from core import Application as Melodi
from core.utils import get_local_ip

def save_env_state(env):
    os.makedirs("config", exist_ok=True)
    with open("config/env.txt", "w") as f:
        f.write(env)

app = Melodi()

if __name__ == "__main__":
    save_env_state('dev')
    port = 3000
    app.running_port = port
    app.process_manager_port = port + 1
    app.process_manager_token = os.environ.get("MELODI_PROCESS_MANAGER_TOKEN", os.environ.get("MELODI_SIDECAR_TOKEN", "melodi_secret_token_123"))
    app.websocket_port = port + 2
    app.websocket_secret = os.environ.get("MELODI_WEBSOCKET_SECRET", "melodi_ws_secret_456")
    app.env = "dev"
    print(f"Adresse IP locale: http://{get_local_ip()}:{port}")
    # app.run(host="localhost", port=port, debug=True)
    app.run(host="0.0.0.0", port=port, debug=True)
else:
    save_env_state('prod')
    app.running_port = int(os.environ.get("PORT", 5000))
    app.process_manager_port = app.running_port + 1
    app.process_manager_token = os.environ.get("MELODI_PROCESS_MANAGER_TOKEN", os.environ.get("MELODI_SIDECAR_TOKEN", "melodi_secret_token_123"))
    app.websocket_port = app.running_port + 2
    app.websocket_secret = os.environ.get("MELODI_WEBSOCKET_SECRET", "melodi_ws_secret_456")
    app.env = "prod"
    app = app.get_server()
