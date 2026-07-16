def reload():
    from core.utils import get_env_state, get_os_type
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
            import asyncio
            os_type = get_os_type()
            if os_type == "windows":
                cmd = "timeout 1 && for /f \"tokens=5\" %a in ('netstat -aon ^| findstr :3000') do taskkill /F /PID %a & python main.py"
            else:
                cmd = "sleep 1 && fuser -k 3000/tcp && sleep 1.5 && ./dev.sh"
            
            subprocess.Popen(cmd, shell=True, start_new_session=True)

            async def delayed_exit():
                await asyncio.sleep(0.1)
                os._exit(0)

            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(delayed_exit())
                else:
                    sys.exit(0)
            except Exception:
                sys.exit(0)
            return {"status": "success", "message": "Rechargement planifié"}
        except Exception as e:
            return {"status": "error", "message": str(e)}