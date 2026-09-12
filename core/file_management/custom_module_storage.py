from __future__ import annotations

import asyncio
from typing import Union, List, Dict, Any, TYPE_CHECKING
from .storage_interface import StorageInterface, StorageFile

if TYPE_CHECKING:
    from core import Application


class CustomModuleStorage(StorageInterface):
    """
    Storage backend that delegates file operations to a custom module via ActionManager.
    The target module must register standard storage actions using `self.add_action(...)`:
    - `storage_save`: payload {"file": file, "filename": filename, "path_dir": path_dir, "access_rights": access_rights, "visibility": visibility}
    - `storage_get_url`: payload {"filename": filename, "path_dir": path_dir}
    - `storage_read`: payload {"filename": filename, "path_dir": path_dir}
    - `storage_get_metadata`: payload {"filename": filename, "path_dir": path_dir}
    - `storage_update`: payload {"filename": filename, "new_file": new_file, "path_dir": path_dir}
    - `storage_delete`: payload {"filename": filename, "path_dir": path_dir}
    """

    def __init__(self, app: Application, target_module: str):
        self.app = app
        self.target_module = target_module

    async def save(
        self,
        file,
        filename: str,
        path_dir: Union[str, List[str]] = "",
        access_rights: str = "rw",
        visibility: str = "private"
    ) -> StorageFile:
        payload = {
            "file": file,
            "filename": filename,
            "path_dir": path_dir,
            "access_rights": access_rights,
            "visibility": visibility
        }
        res = await self.app.hook_manager.action.execute(self.target_module, "storage_save", payload)
        if isinstance(res, StorageFile):
            return res
        elif isinstance(res, dict):
            return StorageFile(**res)
        return StorageFile(
            filename=filename,
            path_dir=str(path_dir),
            file_size=0,
            mime_type="application/octet-stream",
            storage_backend=f"custom:{self.target_module}"
        )

    def get_public_url(self, filename: str, path_dir: Union[str, List[str]] = "") -> str:
        payload = {"filename": filename, "path_dir": path_dir}
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # If called within event loop without await
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(
                        asyncio.run,
                        self.app.hook_manager.action.execute(self.target_module, "storage_get_url", payload)
                    )
                    return future.result()
            return loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "storage_get_url", payload)
            )
        except Exception:
            return f"/media/{filename}"

    def read(self, filename: str, path_dir: Union[str, List[str]] = "") -> bytes:
        payload = {"filename": filename, "path_dir": path_dir}
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "storage_read", payload)
            )
        except Exception:
            return b""

    def get_metadata(self, filename: str, path_dir: Union[str, List[str]] = "") -> Dict[str, Any]:
        payload = {"filename": filename, "path_dir": path_dir}
        try:
            loop = asyncio.get_event_loop()
            return loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "storage_get_metadata", payload)
            )
        except Exception:
            return {}

    def update(self, filename: str, new_file, path_dir: Union[str, List[str]] = "") -> bool:
        payload = {"filename": filename, "new_file": new_file, "path_dir": path_dir}
        try:
            loop = asyncio.get_event_loop()
            return bool(loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "storage_update", payload)
            ))
        except Exception:
            return False

    def delete(self, filename: str, path_dir: Union[str, List[str]] = "") -> bool:
        payload = {"filename": filename, "path_dir": path_dir}
        try:
            loop = asyncio.get_event_loop()
            return bool(loop.run_until_complete(
                self.app.hook_manager.action.execute(self.target_module, "storage_delete", payload)
            ))
        except Exception:
            return False
