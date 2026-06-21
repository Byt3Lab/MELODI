from .action_manager import ActionManager
from .filter_manager import FilterManager
from .event_listener import EventListener

class HookManager():
    def __init__(self):
        self.action = ActionManager()
        self.filter = FilterManager()
        self.event_listener = EventListener()