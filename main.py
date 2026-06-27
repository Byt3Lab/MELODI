#!/usr/bin/env python3
from core import Application as Melodi
from core.utils import get_local_ip, get_cpu_count

app = Melodi()

if __name__ == "__main__":
    # port = app.config.PORT
    port = 3000
    print(f"Votre adresse IP locale est : http://{get_local_ip()}:{port}")
    # app.run(host="localhost", port=port, debug=True)
    app.run(host="0.0.0.0", port=port, debug=True)
else:
    app = app.get_server()
