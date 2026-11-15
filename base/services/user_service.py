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
            # Mettre à jour la date de dernière connexion
            from datetime import datetime
            await rep.update_user(user.user_id, {"last_login_at": datetime.now()})
            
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

            # Récupérer les agences associées à l'utilisateur
            branches = []
            active_branch = None
            try:
                # S'assurer que le cache RBAC est initialisé
                await self.app.init_rbac_cache()
                user_permissions_cache = self.app.cache.get("user_permissions") or {}
                user_perms = user_permissions_cache.get(user.user_id, [])
                has_branch_read = "base.branches:read" in user_perms or "base.branches:*" in user_perms

                async with self.app.db.get_session() as session:
                    from modules.melodi_branches.models.branch_model import UserBranchModel, BranchModel
                    if user.is_sudo or has_branch_read:
                        stmt = select(BranchModel)
                        res = await session.execute(stmt)
                        all_b = list(res.scalars().all())
                        branches = [{
                            "id": b.branch_id,
                            "name": b.name,
                            "code": getattr(b, "code", "") or "",
                            "country": getattr(b, "country", "") or "",
                            "city": getattr(b, "city", "") or ""
                        } for b in all_b]
                        active_branch = branches[0]["id"] if branches else None
                    else:
                        stmt = select(
                            UserBranchModel.branch_id,
                            UserBranchModel.is_default,
                            BranchModel.name,
                            BranchModel.code,
                            BranchModel.country,
                            BranchModel.city
                        ).join(
                            BranchModel, BranchModel.branch_id == UserBranchModel.branch_id
                        ).where(UserBranchModel.user_id == user.user_id)
                        res = await session.execute(stmt)
                        user_branches_list = list(res.all())
                        branches = [{
                            "id": ub[0],
                            "name": ub[2],
                            "code": ub[3] or "",
                            "country": ub[4] or "",
                            "city": ub[5] or ""
                        } for ub in user_branches_list]
                        
                        default_branch = next((ub[0] for ub in user_branches_list if ub[1]), None)
                        if not default_branch and branches:
                            default_branch = branches[0]["id"]
                        active_branch = default_branch
            except Exception as e:
                print(f"Erreur lors de la récupération des agences pour {user.username}: {e}")

            payload = {
                "user_id": user.user_id,
                "username": user.username,
                "email": user.contact.email if user.contact else None,
                "is_sudo": user.is_sudo,
                "roles": roles,
                "branches": branches,
                "active_branch": active_branch
            }
            # Initialiser le cache RBAC
            await self.app.init_rbac_cache()
            return payload
        return False