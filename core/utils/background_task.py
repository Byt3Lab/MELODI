import asyncio
import threading
import inspect
from typing import Callable, Any

# Set pour garder une référence forte aux tâches en cours et éviter le Garbage Collection
# Cela permet d'éviter que les tâches asynchrones ne soient supprimées prématurément par le GC.
_background_tasks = set()

def run_background(func: Callable, *args, **kwargs) -> Any:
    """
    Exécute une fonction en arrière-plan de manière non bloquante.
    
    - Si une boucle d'événements asyncio est en cours :
        - Si func est asynchrone (async def), elle est planifiée via loop.create_task.
        - Si func est synchrone (def), elle est exécutée dans un thread séparé via asyncio.to_thread
          pour ne pas bloquer la boucle d'événements.
    - Si aucune boucle n'est active :
        - La fonction est exécutée dans un nouveau thread via threading.Thread.
    
    Retourne l'objet Task (asyncio) ou Thread (threading) créé.
    """
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            if inspect.iscoroutinefunction(func):
                task = loop.create_task(func(*args, **kwargs))
            else:
                task = loop.create_task(asyncio.to_thread(func, *args, **kwargs))
            
            _background_tasks.add(task)
            task.add_done_callback(_background_tasks.discard)
            return task
    except RuntimeError:
        # Pas de boucle asyncio active ou loop non démarrée, on bascule sur un thread standard
        # On utilise daemon=True pour ne pas bloquer l'arrêt du programme
        thread = threading.Thread(target=func, args=args, kwargs=kwargs, daemon=True)
        thread.start()
        return thread
