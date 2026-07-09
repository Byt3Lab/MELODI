#!/usr/bin/env python3
import os
from core import Application as Melodi
from core.utils import get_local_ip, get_cpu_count

def save_env_state(env):
    os.makedirs("config", exist_ok=True)
    with open("config/env.txt", "w") as f:
        f.write(env)

app = Melodi()

if __name__ == "__main__":
    save_env_state('dev')
    # port = app.config.PORT
    port = 3000
    print(f"Votre adresse IP locale est : http://{get_local_ip()}:{port}")
    # app.run(host="localhost", port=port, debug=True)
    app.run(host="0.0.0.0", port=port, debug=True)
else:
    save_env_state('prod')
    app = app.get_server()
