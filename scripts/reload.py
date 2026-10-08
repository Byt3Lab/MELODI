import os
import json
import requests

def reload(port:int, token:str):
    url = f"http://localhost:{port}/api/reload"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(url, headers=headers, json={}, timeout=1.0)
        status_code = response.status_code
        res_json = response.json()
        return {
            "status": "success" if status_code == 202 else "error",
            "http_code": status_code,
            "message": res_json.get("message", "Request completed"),
            "details": res_json
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"Could not connect to process manager reload service at {url}: {str(e)}"
        }
   
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Reload Melodi via Process Manager")
    parser.add_argument("--port", type=int, help="Melodi application port")
    parser.add_argument("--env", type=str, help="Environment")
    parser.add_argument("--token", type=str, help="Token")
    parser.add_argument("--host", type=str, help="Host")
    args, unknown = parser.parse_known_args()
    
    melodi_port = args.port if args.port else (5000 if args.env == "prod" else 3000)
    process_manager_port = melodi_port + 1
    token = args.token if args.token else os.environ.get("MELODI_PROCESS_MANAGER_TOKEN", os.environ.get("MELODI_SIDECAR_TOKEN", "melodi_secret_token_123"))
    
    reload(process_manager_port, token)