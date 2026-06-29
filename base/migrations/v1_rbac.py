from base.models.role_model import RoleModel, RolePermissionModel, UserRoleModel, RoleInheritanceModel
from base.models.permission_model import PermissionModel

async def migrate(options):
    migration = options["migration"]
    app = migration.app
    # Création des tables via l'ORM
    await app.db.create_all([
        RoleModel,
        PermissionModel,
        RolePermissionModel,
        UserRoleModel,
        RoleInheritanceModel
    ])
    return True
