from abc import ABC, abstractmethod
from core.routing.request import Request
from core.routing.response import Response

class Middleware(ABC):
    def __init__(self, options: dict | None = None):
        if options is not None and not isinstance(options, dict):
            raise TypeError(f"Options doit être un dictionnaire, reçu : {type(options).__name__}")
        self.options = options or {}

    @abstractmethod
    async def handler(self, request: Request, response: Response) -> Response | None:
        """
        Chaque middleware doit implémenter cette méthode.
        - Retourner un objet 'Response' pour stopper la chaîne (court-circuit).
        - Retourner 'None' pour indiquer que tout est OK et continuer.
        """
        pass

    async def execute(self, request: Request, response: Response) -> Response:
        """
        Orchestre l'exécution du middleware et le passage au maillon suivant.
        """
        if not isinstance(request, Request):
            raise TypeError(f"Request doit être une instance de Request, reçu : {type(request).__name__}")
        if not isinstance(response, Response):
            raise TypeError(f"Response doit être une instance de Response, reçu : {type(response).__name__}")

        res = await self.handler(request, response)

        if res is not None:
            return res
        
        return None

__all__ = ["Middleware"]