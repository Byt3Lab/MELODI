def reload():
    import os
    import json
    import urllib.request
    import urllib.error

    # Base path
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    config_path = os.path.join(base_dir, "config", "sidecar_conf.json")

    # Load environment
    env_path = os.path.join(base_dir, "config", "env.txt")
    env = "dev"
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                env = f.read().strip()
        except Exception:
            pass

    default_port = 5001 if env == "prod" else 3001

    # Default values
    host = "127.0.0.1"
    port = default_port
    api_token = "melodi_secret_token_123"

    # Try to load config
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config = json.load(f)
                host = config.get("host", host)
                port_val = int(config.get("port", port))
                if env == "prod" and port_val == 3001:
                    port = 5001
                elif env == "dev" and port_val == 5001:
                    port = 3001
                else:
                    port = port_val
                api_token = config.get("api_token", api_token)
        except Exception as e:
            return {"status": "error", "message": f"Failed to load sidecar config: {str(e)}"}


    url = f"http://{host}:{port}/api/reload"
    req = urllib.request.Request(url, data=b"{}", method="POST")
    req.add_header("Authorization", f"Bearer {api_token}")
    req.add_header("Content-Type", "application/json")

    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            status_code = response.getcode()
            response_body = response.read().decode("utf-8")
            try:
                res_json = json.loads(response_body)
                return {
                    "status": "success" if status_code == 202 else "error",
                    "http_code": status_code,
                    "message": res_json.get("message", "Request completed"),
                    "details": res_json
                }
            except Exception:
                return {
                    "status": "success" if status_code == 202 else "error",
                    "http_code": status_code,
                    "message": f"Raw response: {response_body}"
                }
    except urllib.error.HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
            err_json = json.loads(err_body)
            return {
                "status": "error",
                "http_code": e.code,
                "message": err_json.get("message", e.reason)
            }
        except Exception:
            return {"status": "error", "http_code": e.code, "message": e.reason}
    except Exception as e:
        return {
            "status": "error",
            "message": f"Could not connect to sidecar reload service at {url}: {str(e)}"
        }