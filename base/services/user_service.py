from base.repositories.user_repository import UserRepository
from core.service import Service

class UserService(Service):
    async def list_users(self):
        data = await UserRepository(self.module).get_all_users()
        print(data)
        # return self.response(data=data)

    async def authenticate (self, username: str, password: str):
        payload = {}

        rep = UserRepository(self.module)
        user = await rep.get_user_by_username_or_email(username=username)
        
        if user and await user.verify_password(password=password) :
            # Récupérer les rôles de l'utilisateur
            from base.models.role_model import RoleModel, UserRoleModel
            from core.orm import select
            
            roles = []
            try:
                async with self.app.db.get_session() as session:
                    stmt = select(RoleModel.slug).join(
                        UserRoleModel, UserRoleModel.role_id == RoleModel.role_id
                    ).where(UserRoleModel.user_id == user.user_id)
                    res = await session.execute(stmt)
                    roles = list(res.scalars().all())
            except Exception as e:
                print(f"Erreur lors de la récupération des rôles pour {user.username}: {e}")

            payload = {
                "user_id": user.user_id,
                "username": user.username,
                "email": user.email,
                "is_sudo": user.is_sudo,
                "roles": roles
            }
            # Initialiser le cache RBAC
            await self.app.init_rbac_cache()
            return payload
        return False