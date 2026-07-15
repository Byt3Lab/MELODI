def reload():
    from core.utils import get_env_state
    import os
    import sys
    import signal

    env_state = get_env_state()
    
    if env_state == "prod":
        try:
            # 1. Protection Windows (au cas où tu déploies ou testes sous Windows)
            if not hasattr(signal, "SIGHUP"):
                return {"status": "error", "message": "SIGHUP non supporté sur ce système."}
                
            parent_pid = os.getppid()
            os.kill(parent_pid, signal.SIGHUP)
            return {"status": "success", "message": "Signal de rechargement envoyé (SIGHUP)"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    else:
        try:
            import subprocess
            import sys
            # Tuer l'application sur le port 3000 et redémarrer dev.sh
            cmd = "sleep 0.5 && fuser -k 3000/tcp ; ./dev.sh"
            subprocess.Popen(cmd, shell=True, start_new_session=True)
            sys.exit(0)
        except Exception as e:
            return {"status": "error", "message": str(e)}