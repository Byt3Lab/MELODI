import os
import sys

# Add project root directory to sys.path
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if base_dir not in sys.path:
    sys.path.insert(0, base_dir)

import json
import asyncio
import logging
from quart import Quart, request, jsonify

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("melodi_sidecar")

app = Quart(__name__)

# Parse arguments
import argparse
parser = argparse.ArgumentParser(description="Melodi Sidecar")
parser.add_argument("--token", type=str, help="API token")
parser.add_argument("--port", type=int, help="Sidecar launch port")
parser.add_argument("--melodi-port", type=int, help="Melodi application port")
parser.add_argument("--env", type=str, help="Environment")
args, unknown = parser.parse_known_args()

melodi_port = args.melodi_port
port = args.port
env = args.env
api_token = args.token

base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

config = {
    "api_token": api_token,
    "port": port,
    "host": "127.0.0.1"
}

@app.before_request
async def limit_to_localhost():
    remote_ip = request.remote_addr
    if remote_ip not in ("127.0.0.1", "::1", "localhost"):
        logger.warning(f"Forbidden access attempt from non-localhost IP: {remote_ip}")
        return jsonify({"status": "error", "message": "Forbidden: Localhost only"}), 403


def check_auth(headers):
    """
    Validates the Bearer token in the Authorization header.
    """
    auth_header = headers.get("Authorization")
    if not auth_header:
        return False
    
    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return False
    
    token = parts[1]
    return token == config["api_token"]

from core.utils import get_service_name

async def run_action_async(action_name):
    # Give the server a moment to return the HTTP response first
    await asyncio.sleep(0.1)
    
    service_name = get_service_name()
    if action_name == "start":
        from scripts.start import start
        await asyncio.to_thread(start, port=melodi_port, env=env, service_name=service_name)
    elif action_name == "stop":
        from scripts.stop import stop
        await asyncio.to_thread(stop, port=melodi_port, env=env, service_name=service_name)
    elif action_name == "reload":
        from scripts.restart import restart
        await asyncio.to_thread(restart, port=melodi_port, env=env, service_name=service_name)

def execute_action_background(action_name):
    asyncio.create_task(run_action_async(action_name))

@app.route("/api/start", methods=["POST"])
async def api_start():
    if not check_auth(request.headers):
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    execute_action_background("start")
    return jsonify({"status": "accepted", "message": "Start initiated"}), 202


@app.route("/api/stop", methods=["POST"])
async def api_stop():
    if not check_auth(request.headers):
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    execute_action_background("stop")
    return jsonify({"status": "accepted", "message": "Stop initiated"}), 202


@app.route("/api/reload", methods=["POST"])
async def api_reload():
    from core.utils import write_file, join_paths
    from core import PATH_DIR_CONFIG

    write_file(join_paths(PATH_DIR_CONFIG, "reload_log.txt"), "Melodi is reloading", "a")
    
    if not check_auth(request.headers):
        return jsonify({"status": "error", "message": "Unauthorized"}), 401
    
    execute_action_background("reload")
    return jsonify({"status": "accepted", "message": "Reload initiated"}), 202


@app.route("/api/health", methods=["GET"])
async def api_health():
    return jsonify({"status": "ok"}), 200


if __name__ == "__main__":
    logger.info(f"Starting Melodi Sidecar service on http://{config['host']}:{config['port']}")
    app.run(host=config["host"], port=config["port"])

