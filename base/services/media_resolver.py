from typing import List, Dict, Any, Union
from core.orm import select
from core.file_management.storage import Storage
from base.models.media_model import MediaModel

class MediaResolver:
    """
    Service haute performance pour la résolution d'URLs de médias par lot (Anti-N+1).
    Permet d'injecter les URLs publiques dans une liste d'entités en 1 seule requête SQL.
    """

    @classmethod
    async def resolve(
        cls,
        app,
        entities: List[Union[dict, object]],
        fields: Dict[str, str],
        request_cache: Dict[str, str] = None
    ) -> List[Union[dict, object]]:
        """
        Résout les URLs publiques pour une liste d'entités en 1 seule requête SQL.

        :param app: Instance de l'application MELODI
        :param entities: Liste d'objets ou dictionnaires (ex: liste de produits, utilisateurs, etc.)
        :param fields: Dictionnaire associant le champ media_id au nom du champ d'URL souhaité.
                       Ex: {"logo_media_id": "logo_url", "avatar_media_id": "avatar_url"}
        :param request_cache: Cache mémoire à portée de la requête HTTP
        :return: La liste des entités avec les attributs d'URLs injectés
        """
        if not entities or not fields:
            return entities

        cache = request_cache if request_cache is not None else {}
        storage = Storage(app)

        # 1. Collecter tous les media_id distincts non présents dans le cache
        media_ids_to_fetch = set()

        for entity in entities:
            for media_id_field in fields.keys():
                val = entity.get(media_id_field) if isinstance(entity, dict) else getattr(entity, media_id_field, None)
                if val and isinstance(val, str) and val not in cache:
                    media_ids_to_fetch.add(val)

        # 2. Exécuter 1 seule requête SQL par lot pour charger les métadonnées
        if media_ids_to_fetch:
            async with app.db.get_session() as session:
                stmt = select(MediaModel).where(MediaModel.media_id.in_(list(media_ids_to_fetch)))
                res = await session.execute(stmt)
                fetched_medias = res.scalars().all()

                for media in fetched_medias:
                    cache[media.media_id] = storage.get_public_url(media.filename, media.path_dir, backend=media.storage_backend)

        # 3. Injecter les URLs dans les entités
        for entity in entities:
            for media_id_field, target_url_field in fields.items():
                val = entity.get(media_id_field) if isinstance(entity, dict) else getattr(entity, media_id_field, None)
                resolved_url = cache.get(val) if val else None

                if isinstance(entity, dict):
                    entity[target_url_field] = resolved_url
                else:
                    try:
                        setattr(entity, target_url_field, resolved_url)
                    except Exception:
                        pass

        return entities

    @classmethod
    async def get_url(cls, app, media_id: str, request_cache: Dict[str, str] = None) -> str:
        """Helper pour résoudre l'URL d'un seul media_id avec support du cache."""
        if not media_id:
            return None

        cache = request_cache if request_cache is not None else {}
        if media_id in cache:
            return cache[media_id]

        storage = Storage(app)
        async with app.db.get_session() as session:
            stmt = select(MediaModel).where(MediaModel.media_id == media_id)
            res = await session.execute(stmt)
            media = res.scalar_one_or_none()
            if media:
                url = storage.get_public_url(media.filename, media.path_dir, backend=media.storage_backend)
                cache[media_id] = url
                return url
        return None
