import inspect
from typing import Any
import asyncio

class EventListener:
    def __init__(self):
        self._events:dict[str,dict[str,list]] = {}
        self.background_tasks = set()

    def add(self, module_name:str, event_name: str, callback):
        """Ajoute un callback pour un événement."""
        if not inspect.iscoroutinefunction(callback):
            raise ValueError(f"Le callback pour '{event_name}' doit être une fonction asynchrone (async def).")
        if module_name not in self._events:
            self._events[module_name] = {}
            self._events[module_name][event_name] = []
        elif event_name not in self._events[module_name]:
            self._events[module_name][event_name] = []

        self._events[module_name][event_name].append(callback)

    def remove(self, module_name:str, event_name: str, callback):
        """Supprime un callback d’un événement."""
        if module_name in self._events:
            if event_name in self._events[module_name]:
                if callback in self._events[module_name][event_name]:
                    self._events[module_name][event_name].remove(callback)

    def clear(self, module_name:str, event_name: str):
        """Supprime tous les callbacks d’un événement."""
        if module_name in self._events:
            if event_name in self._events[module_name]:
                self._events[module_name][event_name] = []

    def remove_all(self):
        """Supprime tous les callbacks de tous les événements."""
        self._events.clear()
        
    async def notify(self, module_name:str, event_name: str, data=None):
        """Déclenche l’événement et exécute tous les callbacks associés."""
        for callback in self._events.get(module_name, {}).get(event_name, []):
            task = asyncio.create_task(callback(data)) 
            self.background_tasks.add(task)
            task.add_done_callback(self.background_tasks.discard)

    # Aliases for explicit naming and backward compatibility
    add_event_listener = add
    remove_event_listener = remove
    clear_event_listeners = clear
    remove_all_listeners = remove_all
    notify_event = notify
