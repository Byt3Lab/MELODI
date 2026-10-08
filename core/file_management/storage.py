from __future__ import annotations

from typing import TYPE_CHECKING, Union, List, Any
from werkzeug.utils import secure_filename

if TYPE_CHECKING:
    from core import Application
    from .storage_interface import StorageInterface

from .aws_s3_storage import S3Storage
from .local_storage import LocalStorage
from .gc_storage import GoogleCloudStorage
from .custom_module_storage import CustomModuleStorage

class Storage:
    """
    Main Storage class acting as a Facade/Context for the Strategy pattern.
    Supports multiple concurrent storage backends (Local, AWS S3, Google Cloud, Custom modules).
    """
    def __init__(self, app: Application | None = None):
        self.app = app
        self._backends: dict[str, StorageInterface] = {}
        self._default_backend: StorageInterface = self._initialize_backend()

    @property
    def backend(self) -> StorageInterface:
        return self._default_backend

    @backend.setter
    def backend(self, new_backend: StorageInterface):
        self._default_backend = new_backend

    def _get_config(self, key: str, default: Any = "") -> Any:
        if not self.app or not hasattr(self.app, "config"):
            return default
        cfg = self.app.config
        if isinstance(cfg, dict):
            return cfg.get(key, default)
        return getattr(cfg, key, default)

    def get_default_backend_name(self) -> str:
        name = (
            self._get_config("DEFAULT_STORAGE_BACKEND")
            or self._get_config("TYPE_STORAGE")
            or self._get_config("STORAGE_TYPE")
            or "local"
        )
        return self._normalize_backend_name(name)

    def _normalize_backend_name(self, name: str) -> str:
        clean = (name or "local").strip().lower()
        if clean in ["aws", "s3", "amazon"]:
            return "s3"
        if clean in ["gcs", "gcstorage", "google"]:
            return "gcstorage"
        return clean

    def _create_backend_instance(self, backend_name: str) -> StorageInterface:
        norm = self._normalize_backend_name(backend_name)
        if norm == "s3":
            s3_kwargs = {
                "aws_access_key_id": self._get_config("AWS_ACCESS_KEY_ID"),
                "aws_secret_access_key": self._get_config("AWS_SECRET_ACCESS_KEY"),
                "bucket_name": self._get_config("AWS_BUCKET_NAME"),
                "region_name": self._get_config("AWS_REGION", "us-east-1"),
            }
            endpoint = self._get_config("AWS_ENDPOINT_URL")
            if endpoint:
                s3_kwargs["endpoint_url"] = endpoint
            return S3Storage(**s3_kwargs)
        elif norm in ["gcstorage", "gcs"]:
            return GoogleCloudStorage(
                bucket_name=self._get_config("GCS_BUCKET_NAME"),
                credentials_path=self._get_config("GOOGLE_APPLICATION_CREDENTIALS")
            )
        elif norm == "custom_module" or norm.startswith("custom:"):
            target_module = norm.split(":", 1)[1] if ":" in norm else self._get_config("CUSTOM_STORAGE_MODULE")
            return CustomModuleStorage(app=self.app, target_module=target_module)
        else:
            # Vérifier si le service est enregistré dans le registre dynamique
            try:
                from base.services.storage_service_registry import StorageServiceRegistry
                registry = StorageServiceRegistry.get_instance(self.app)
                desc = registry.get_service(norm)
                if desc:
                    if desc.backend is not None:
                        try:
                            from base.services.storage_service_registry import validate_storage_backend
                            is_valid, _ = validate_storage_backend(desc.backend)
                            if is_valid:
                                return desc.backend
                        except Exception:
                            return desc.backend
                    if desc.module and desc.module != "base":
                        return CustomModuleStorage(app=self.app, target_module=desc.module)
            except Exception:
                pass

            return LocalStorage(base_path=self._get_config("PATH_DIR_STORAGE", "./storage"))

    def _initialize_backend(self) -> StorageInterface:
        default_name = self.get_default_backend_name()
        backend = self._create_backend_instance(default_name)
        self._backends[default_name] = backend
        return backend

    def get_backend(self, name: str | None = None) -> StorageInterface:
        """
        Returns the requested storage backend instance (cached or lazily created).
        Falls back to default backend if None or empty.
        """
        if not name:
            return self._default_backend

        norm = self._normalize_backend_name(name)
        if norm in self._backends:
            return self._backends[norm]

        created = self._create_backend_instance(norm)
        self._backends[norm] = created
        return created

    def register_backend(self, name: str, backend: StorageInterface):
        """Manually registers an existing StorageInterface instance under a name."""
        norm = self._normalize_backend_name(name)
        self._backends[norm] = backend

    def unregister_backend(self, name: str) -> bool:
        """Unregisters and removes a storage backend instance from cache."""
        norm = self._normalize_backend_name(name)
        if norm in self._backends:
            del self._backends[norm]
            return True
        return False

    def reload_backend(self):
        """Re-initializes the storage backend using updated app.config settings."""
        self._backends.clear()
        self._default_backend = self._initialize_backend()

    def reload_backends(self):
        """Alias for reload_backend."""
        self.reload_backend()

    async def save(
        self,
        file,
        path_dir: Union[str, List[str]] = "",
        access_rights="rw",
        visibility="private",
        custom_filename: str = None,
        backend: str | None = None
    ):
        """
        Sauvegarde un fichier uploadé et retourne un StorageFile.
        Peut cibler un backend de stockage spécifique ou utiliser le backend par défaut.
        """
        orig_name = getattr(file, "filename", None) or getattr(file, "name", "file")
        raw_name = custom_filename or orig_name
        filename = secure_filename(raw_name)
        if not filename:
            import uuid
            filename = f"file_{uuid.uuid4().hex[:8]}"
        target_backend = self.get_backend(backend)
        return await target_backend.save(file, filename, path_dir, access_rights, visibility)

    def get_public_url(self, filename: str, path_dir: Union[str, List[str]] = '', backend: str | None = None) -> str:
        """
        Retourne l'URL publique d'accès au fichier depuis le backend de stockage spécifié ou par défaut.
        """
        return self.get_backend(backend).get_public_url(filename, path_dir)

    def read(self, filename, path_dir: Union[str, List[str]] = '', backend: str | None = None):
        """
        Retourne le contenu d’un fichier depuis le backend ciblé ou par défaut.
        """
        return self.get_backend(backend).read(filename, path_dir)

    def get_metadata(self, filename, path_dir: Union[str, List[str]] = '', backend: str | None = None):
        """
        Retourne les métadonnées d’un fichier depuis le backend ciblé ou par défaut.
        """
        return self.get_backend(backend).get_metadata(filename, path_dir)

    def update(self, filename, new_file, path_dir: Union[str, List[str]] = '', backend: str | None = None):
        """
        Remplace le contenu d’un fichier et met à jour les métadonnées sur le backend ciblé ou par défaut.
        """
        return self.get_backend(backend).update(filename, new_file, path_dir)

    def delete(self, filename, path_dir: Union[str, List[str]] = '', backend: str | None = None):
        """
        Supprime un fichier et son fichier de métadonnées sur le backend ciblé ou par défaut.
        """
        return self.get_backend(backend).delete(filename, path_dir)

    @staticmethod
    async def test_connection(type: str = "local", app: Application | None = None, **kwargs) -> dict:
        """
        Tests configuration and access for a target storage backend.
        Returns dict: success (bool), message (str), ping_ms (float).
        """
        import time
        start = time.perf_counter()
        try:
            if type == "local":
                base_path = kwargs.get("base_path") or "./storage"
                LocalStorage(base_path=base_path)
            elif type in ["s3", "aws"]:
                S3Storage(
                    aws_access_key_id=kwargs.get("aws_access_key_id", ""),
                    aws_secret_access_key=kwargs.get("aws_secret_access_key", ""),
                    bucket_name=kwargs.get("aws_bucket_name", ""),
                    region_name=kwargs.get("aws_region", "us-east-1"),
                    endpoint_url=kwargs.get("aws_endpoint_url") or None
                )
            elif type in ["gcs", "gcstorage"]:
                GoogleCloudStorage(
                    bucket_name=kwargs.get("gcs_bucket_name", ""),
                    credentials_path=kwargs.get("gcs_credentials_path", "")
                )
            elif type == "custom_module":
                target_module = kwargs.get("target_module")
                if not target_module:
                    return {"success": False, "message": "Aucun module de stockage cible n'a été spécifié.", "ping_ms": 0}
                if app and hasattr(app, "module_manager"):
                    if target_module not in getattr(app.module_manager, "modules", {}):
                        return {"success": False, "message": f"Le module '{target_module}' n'est pas actif.", "ping_ms": 0}
                CustomModuleStorage(app=app, target_module=target_module)
            else:
                return {"success": False, "message": f"Type de stockage inconnu: {type}", "ping_ms": 0}

            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            return {"success": True, "message": f"Backend de stockage ({type}) valide et opérationnel !", "ping_ms": elapsed_ms}
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

