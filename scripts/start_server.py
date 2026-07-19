import os
import sys
import subprocess

def start_server(port):
    # Auto-activate venv
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    venv_bin = os.path.join(base_dir, "venv", "bin")
    os.environ["PATH"] = venv_bin + os.path.pathsep + os.environ.get("PATH", "")

    activate_this = os.path.join(venv_bin, "activate_this.py")
    if os.path.exists(activate_this):
        with open(activate_this) as f:
            exec(f.read(), {'__file__': activate_this})
    else:
        import site
        lib_dir = os.path.join(base_dir, "venv", "lib")
        if os.path.exists(lib_dir):
            for subdir in os.listdir(lib_dir):
                site_pack = os.path.join(lib_dir, subdir, "site-packages")
                if os.path.exists(site_pack):
                    site.addsitedir(site_pack)

    from core.utils import get_os_type, get_cpu_count, get_service_name

    service_name = get_service_name()
    os_type = get_os_type()
    cpu_count = get_cpu_count()
    # num_workers = cpu_count * 2 + 1
    num_workers = 2

    def start_on_linux():
        # Use hypercorn from venv if found
        hypercorn_cmd = os.path.join(venv_bin, "hypercorn") if os.path.exists(os.path.join(venv_bin, "hypercorn")) else "hypercorn"
        subprocess.Popen([hypercorn_cmd, "main:app", "--workers", str(num_workers), "--bind", f"0.0.0.0:{port}"])

    def start_on_windows():
        python_cmd = os.path.join(venv_bin, "python") if os.path.exists(os.path.join(venv_bin, "python")) else "python"
        subprocess.Popen([python_cmd, "main.py"])

    if os_type == "linux":
        start_on_linux()
    elif os_type == "windows":
        start_on_windows()
    else:
        print(f"OS not supported: {os_type}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Start Melodi Server")
    parser.add_argument("--port", type=int, help="Melodi server port")
    args, unknown = parser.parse_known_args()
    
    start_server(args.port)