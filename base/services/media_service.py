import uuid
import math
import mimetypes
from datetime import datetime
from typing import List, Union, Dict, Any, Optional

from core.service import Service
from core.file_management.storage import Storage
from core.orm import select, func
from base.models.media_model import MediaModel


class MediaService(Service):
    def __init__(self, module_or_app=None):
        if hasattr(module_or_app, "app") and module_or_app.app:
            self.module = module_or_app
            self.app = module_or_app.app
        else:
            self.app = module_or_app
            if hasattr(module_or_app, "module_manager"):
                self.module = module_or_app.module_manager.get_module("base")
            else:
                self.module = getattr(module_or_app, "base_module", None)
        self.storage = Storage(self.app)

    def _determine_media_type(self, mime_type: str, filename: str) -> str:
        mime = (mime_type or "").lower()
        ext = filename.split(".")[-1].lower() if "." in filename else ""

        if mime.startswith("image/"):
            return "image"
        if mime.startswith("video/"):
            return "video"
        if mime.startswith("audio/"):
            return "audio"
        if mime in ["application/pdf", "application/msword", "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "application/vnd.ms-excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "application/vnd.ms-powerpoint", "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    "text/plain", "text/csv"] or ext in ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "csv"]:
            return "document"
        if mime in ["application/zip", "application/x-tar", "application/x-gzip", "application/x-7z-compressed", "application/x-rar-compressed"] or ext in ["zip", "tar", "gz", "7z", "rar"]:
            return "archive"

        return "other"

    def get_public_url(self, filename: str, path_dir: str = "", storage_backend: Optional[str] = None) -> str:
        """Résout l'URL publique directe d'un fichier via Storage sur le backend ciblé."""
        return self.storage.get_public_url(filename, path_dir, backend=storage_backend)

    def format_media_dict(self, media: MediaModel) -> Dict[str, Any]:
        """Convertit un modèle MediaModel en dictionnaire enrichi d'URL publique."""
        if not media:
            return None

        url = self.get_public_url(media.filename, media.path_dir, media.storage_backend)
        
        # Générer des URLs de miniatures si des variantes existent
        variants_data = {}
        if media.variants and isinstance(media.variants, dict):
            for var_key, var_val in media.variants.items():
                if isinstance(var_val, dict) and "filename" in var_val:
                    var_path = var_val.get("path_dir", media.path_dir)
                    variants_data[var_key] = self.get_public_url(var_val["filename"], var_path, media.storage_backend)

        thumbnail_url = variants_data.get("thumbnail") or (url if media.media_type == "image" else None)

        return {
            "id": media.media_id,
            "media_id": media.media_id,
            "filename": media.filename,
            "original_name": media.original_name,
            "path_dir": media.path_dir,
            "file_size": media.file_size,
            "mime_type": media.mime_type,
            "media_type": media.media_type,
            "width": media.width,
            "height": media.height,
            "title": media.title or media.original_name or media.filename,
            "alt_text": media.alt_text or "",
            "caption": media.caption or "",
            "description": media.description or "",
            "variants": media.variants,
            "url": url,
            "thumbnail_url": thumbnail_url,
            "module_name": media.module_name,
            "entity_type": media.entity_type,
            "entity_id": media.entity_id,
            "storage_backend": media.storage_backend,
            "created_at": media.created_at.isoformat() if media.created_at else None,
            "updated_at": media.updated_at.isoformat() if media.updated_at else None,
            "created_by_user_id": media.created_by_user_id
        }

    async def upload_media(
        self,
        file,
        title: str = None,
        alt_text: str = None,
        caption: str = None,
        description: str = None,
        module_name: str = None,
        entity_type: str = None,
        entity_id: str = None,
        user_id: str = None,
        storage_backend: str = None
    ) -> Dict[str, Any]:
        """
        Téléverse un fichier via Storage et enregistre le MediaModel en base de données.
        Supporte la sélection explicite d'un mode de stockage actif ou bascule sur le mode par défaut.
        """
        from base.services.storage_service_registry import StorageServiceRegistry
        from base.repositories.setting_repository import SettingRepository
        registry = StorageServiceRegistry.get_instance(self.app)
        repo = SettingRepository(self.module or self.app)
        active_ids = await registry.get_active_service_ids(repo)

        target_backend = registry.normalize_id(storage_backend) if storage_backend else None
        if not target_backend or target_backend not in active_ids:
            target_backend = await registry.get_default_service_id(repo)

        media_id = uuid.uuid4().hex
        orig_filename = getattr(file, "filename", None) or getattr(file, "name", "file")
        ext = f".{orig_filename.split('.')[-1]}" if "." in orig_filename else ""
        
        path_dir = f"media/{datetime.now():%Y/%m}"
        custom_name = f"{media_id}{ext}"

        # Sauvegarde physique via la façade Storage avec backend ciblé
        storage_file = await self.storage.save(
            file,
            path_dir=path_dir,
            access_rights="rw",
            visibility="public",
            custom_filename=custom_name,
            backend=target_backend
        )

        media_type = self._determine_media_type(storage_file.mime_type, orig_filename)

        async with self.app.db.get_session() as session:
            media_record = MediaModel(
                media_id=media_id,
                filename=storage_file.filename,
                original_name=orig_filename,
                path_dir=storage_file.path_dir,
                file_size=storage_file.file_size,
                mime_type=storage_file.mime_type,
                media_type=media_type,
                width=storage_file.width,
                height=storage_file.height,
                title=title or orig_filename,
                alt_text=alt_text or "",
                caption=caption or "",
                description=description or "",
                variants=None,
                module_name=module_name,
                entity_type=entity_type,
                entity_id=entity_id,
                storage_backend=storage_file.storage_backend or target_backend,
                created_at=datetime.now(),
                updated_at=datetime.now(),
                created_by_user_id=user_id
            )
            session.add(media_record)
            await session.commit()
            await session.refresh(media_record)

        return self.format_media_dict(media_record)

    async def get_media_by_id(self, media_id: str) -> Optional[Dict[str, Any]]:
        """Récupère un média par son identifiant media_id avec URL résolue."""
        if not media_id:
            return None

        async with self.app.db.get_session() as session:
            stmt = select(MediaModel).where(MediaModel.media_id == media_id)
            res = await session.execute(stmt)
            media = res.scalar_one_or_none()
            return self.format_media_dict(media) if media else None

    async def get_url(self, media_id: str) -> Optional[str]:
        """Récupère l'URL publique associée à un media_id."""
        if not media_id:
            return None
        media_dict = await self.get_media_by_id(media_id)
        return media_dict.get("url") if media_dict else None

    async def list_media(
        self,
        page: int = 1,
        per_page: int = 20,
        search: str = None,
        media_type: str = None,
        storage_backend: str = None,
        module_name: str = None,
        entity_type: str = None,
        entity_id: str = None,
        sort: str = "created_desc"
    ) -> Dict[str, Any]:
        """
        Recherche et liste les médias avec filtres et pagination.
        """
        page = max(1, page)
        per_page = max(1, min(100, per_page))
        offset = (page - 1) * per_page

        async with self.app.db.get_session() as session:
            stmt = select(MediaModel)

            # Filtres
            if search:
                term = f"%{search.strip()}%"
                stmt = stmt.where(
                    (MediaModel.title.ilike(term)) |
                    (MediaModel.original_name.ilike(term)) |
                    (MediaModel.filename.ilike(term)) |
                    (MediaModel.description.ilike(term))
                )

            if media_type and media_type != "all":
                stmt = stmt.where(MediaModel.media_type == media_type)

            if storage_backend and storage_backend != "all":
                from base.services.storage_service_registry import StorageServiceRegistry
                norm_sb = StorageServiceRegistry.normalize_id(storage_backend)
                stmt = stmt.where(MediaModel.storage_backend == norm_sb)

            if module_name:
                stmt = stmt.where(MediaModel.module_name == module_name)

            if entity_type:
                stmt = stmt.where(MediaModel.entity_type == entity_type)

            if entity_id:
                stmt = stmt.where(MediaModel.entity_id == entity_id)

            # Compter le total
            count_stmt = select(func.count()).select_from(stmt.subquery())
            total_res = await session.execute(count_stmt)
            total_items = total_res.scalar() or 0

            # Tri
            if sort == "created_asc":
                stmt = stmt.order_by(MediaModel.created_at.asc())
            elif sort == "name_asc":
                stmt = stmt.order_by(MediaModel.title.asc())
            elif sort == "name_desc":
                stmt = stmt.order_by(MediaModel.title.desc())
            elif sort == "size_desc":
                stmt = stmt.order_by(MediaModel.file_size.desc())
            else:
                stmt = stmt.order_by(MediaModel.created_at.desc())

            stmt = stmt.limit(per_page).offset(offset)
            res = await session.execute(stmt)
            items = list(res.scalars().all())

            formatted_items = [self.format_media_dict(item) for item in items]
            total_pages = math.ceil(total_items / per_page) if total_items > 0 else 1

            return {
                "items": formatted_items,
                "total": total_items,
                "page": page,
                "per_page": per_page,
                "total_pages": total_pages
            }

    async def update_media_metadata(self, media_id: str, data: dict) -> Optional[Dict[str, Any]]:
        """Mets à jour les métadonnées d'un média."""
        async with self.app.db.get_session() as session:
            stmt = select(MediaModel).where(MediaModel.media_id == media_id)
            res = await session.execute(stmt)
            media = res.scalar_one_or_none()
            if not media:
                return None

            allowed_fields = ["title", "alt_text", "caption", "description", "module_name", "entity_type", "entity_id", "variants"]
            for field in allowed_fields:
                if field in data:
                    setattr(media, field, data[field])

            media.updated_at = datetime.now()
            await session.commit()
            await session.refresh(media)
            return self.format_media_dict(media)

    async def delete_media(self, media_id: str) -> bool:
        """Supprime le modèle en BDD et le fichier physique du stockage."""
        async with self.app.db.get_session() as session:
            stmt = select(MediaModel).where(MediaModel.media_id == media_id)
            res = await session.execute(stmt)
            media = res.scalar_one_or_none()
            if not media:
                return False

            # Suppression physique
            try:
                self.storage.delete(media.filename, media.path_dir, backend=media.storage_backend)
            except Exception as e:
                print(f"Warning: Exception while deleting physical storage file for media {media_id}: {e}")

            # Suppression BDD
            await session.delete(media)
            await session.commit()
            return True

    async def attach(self, media_id: str, module_name: str, entity_type: str, entity_id: str) -> bool:
        """Attache un média à une entité métier spécifique."""
        res = await self.update_media_metadata(media_id, {
            "module_name": module_name,
            "entity_type": entity_type,
            "entity_id": entity_id
        })
        return bool(res)

    async def detach(self, media_id: str) -> bool:
        """Détache un média d'une entité métier."""
        res = await self.update_media_metadata(media_id, {
            "module_name": None,
            "entity_type": None,
            "entity_id": None
        })
        return bool(res)
