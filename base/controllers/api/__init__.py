from .auth import LoginAPIController
from .modules import (
    AdminModulesAPIController, UploadModuleToInstallController, UploadModuleToUpdateController,
    UploadCoreToUpdateController, OnModuleAPIController, OffModuleAPIController, RemoveModuleAPIController,
)
from .system import StatusController, InstallAPIController, NotFoundAPIController, RestartServerController, TestAsyncController
