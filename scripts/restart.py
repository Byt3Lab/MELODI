from scripts.stop import stop
from scripts.start import start
from core.utils import get_service_name 
   
def restart(port:int, env:str, service_name:str):
    from core.utils import write_file, join_paths
    from core import PATH_DIR_CONFIG

    write_file(join_paths(PATH_DIR_CONFIG, "restart_log.txt"), "Melodi is restarting", "a")
    
    stop(port, env, service_name)
    start(port, env, service_name)

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Restart Melodi")
    parser.add_argument("--port", type=int, help="Melodi application port")
    parser.add_argument("--env", type=str, help="Environment")
    parser.add_argument("--service_name", type=str, default=get_service_name(), help="Melodi service name")
    args, unknown = parser.parse_known_args()
    
    restart(args.port, args.env,args.service_name)
