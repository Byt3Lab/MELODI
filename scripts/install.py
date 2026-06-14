import subprocess
from core.utils import get_os_type

os_type = get_os_type()

if os_type == "linux":
    subprocess.run(["sudo", "apt", "update"])
    subprocess.run(["sudo", "apt", "install", "python3-pip"])
    subprocess.run(["pip", "install", "-r", "requirements.txt"])
elif os_type == "windows":
    subprocess.run(["pip", "install", "-r", "requirements.txt"])
else:
    print("OS not supported")