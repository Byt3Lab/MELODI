#!/usr/bin/env python3
from core import Application as Melodi

def get_local_ip():
    import socket

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        local_ip = s.getsockname()[0]
    except Exception:
        local_ip = '127.0.0.1'
    finally:
        s.close()
    return local_ip

app = Melodi()

if __name__ == "__main__":
    port = app.config.PORT
    print(f"Votre adresse IP locale est : http://{get_local_ip()}:{port}")
    app.run(host="localhost", port=port, debug=True)
    # app.run(host="0.0.0.0", port=port, debug=True)
else:
    app = app.get_server()
