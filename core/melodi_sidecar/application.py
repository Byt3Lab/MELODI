import os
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

# Base path
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_CONFIG_PATH = os.path.join(base_dir, "config", "sidecar_conf.json")
ENV_PATH = os.path.join(base_dir, "config", "env.txt")

# Determine environment
env = "dev"
if os.path.exists(ENV_PATH):
    try:
        with open(ENV_PATH, "r", encoding="utf-8") as f:
            env = f.read().strip()
    except Exception:
        pass

default_port = 5001 if env == "prod" else 3001

# Load configuration from file or env
config = {
    "api_token": os.environ.get("MELODI_SIDECAR_TOKEN", "melodi_secret_token_123"),
    "port": int(os.environ.get("MELODI_SIDECAR_PORT", default_port)),
    "host": os.environ.get("MELODI_SIDECAR_HOST", "127.0.0.1"),
    "commands": {
        "start": os.environ.get("MELODI_SIDECAR_CMD_START", "python3 main.py"),
        "stop": os.environ.get("MELODI_SIDECAR_CMD_STOP", "fuser -k 3000/tcp"),
        "reload": os.environ.get("MELODI_SIDECAR_CMD_RELOAD", "fuser -k 3000/tcp && python3 main.py")
    }
}

if os.path.exists(DEFAULT_CONFIG_PATH):
    try:
        with open(DEFAULT_CONFIG_PATH, "r", encoding="utf-8") as f:
            file_config = json.load(f)
            # Update config keys
            if "api_token" in file_config:
                config["api_token"] = file_config["api_token"]
            if "port" in file_config:
                port_val = int(file_config["port"])
                if env == "prod" and port_val == 3001:
                    config["port"] = 5001
                elif env == "dev" and port_val == 5001:
                    config["port"] = 3001
                else:
                    config["port"] = port_val
            if "host" in file_config:
                config["host"] = file_config["host"]
            if "commands" in file_config and isinstance(file_config["commands"], dict):
                config["commands"].update(file_config["commands"])
        logger.info(f"Loaded configuration from {DEFAULT_CONFIG_PATH}")
    except Exception as e:
        logger.error(f"Failed to load configuration from {DEFAULT_CONFIG_PATH}: {e}")

else:
    # Save the default configuration for ease of use
    try:
        os.makedirs(os.path.dirname(DEFAULT_CONFIG_PATH), exist_ok=True)
        with open(DEFAULT_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)
        logger.info(f"Created default configuration at {DEFAULT_CONFIG_PATH}")
    except Exception as e:
        logger.error(f"Failed to create default configuration file: {e}")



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


async def run_subprocess_command(action_name, cmd_string):
    """
    Executes a shell command asynchronously in the background.
    """
    logger.info(f"Executing action '{action_name}': {cmd_string}")
    try:
        process = await asyncio.create_subprocess_shell(
            cmd_string,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        stdout, stderr = await process.communicate()
        
        if process.returncode == 0:
            logger.info(f"Action '{action_name}' executed successfully.")
            if stdout:
                logger.debug(f"stdout: {stdout.decode().strip()}")
        else:
            logger.error(
                f"Action '{action_name}' failed with exit code {process.returncode}.\n"
                f"stderr: {stderr.decode().strip()}"
            )
    except Exception as e:
        logger.error(f"Failed to execute action '{action_name}': {e}")


def execute_action_background(action_name):
    """
    Retrieves the configured command and schedules it to run in the background.
    """
    cmd = config["commands"].get(action_name)
    if not cmd:
        logger.error(f"No command configured for action '{action_name}'")
        return False
    
    # Schedule the task on the event loop without awaiting it
    asyncio.create_task(run_subprocess_command(action_name, cmd))
    return True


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

