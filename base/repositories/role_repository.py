from core.db import Repository
from base.models.role_model import RoleModel, RolePermissionModel, UserRoleModel, RoleInheritanceModel
from base.models.permission_model import PermissionModel
from core.orm import select

class RoleRepository(Repository):
    async def get_all_roles(self):
        async with self.get_session() as session:
            stmt = select(RoleModel).order_by(RoleModel.name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_role_by_id(self, role_id: str):
        async with self.get_session() as session:
            stmt = select(RoleModel).filter_by(role_id=role_id)
            res = await session.execute(stmt)
            return res.scalars().first()

    async def get_role_by_slug(self, slug: str):
        async with self.get_session() as session:
            stmt = select(RoleModel).filter_by(slug=slug)
            res = await session.execute(stmt)
            return res.scalars().first()

    async def create_role(self, role_data: dict):
        async with self.get_session() as session:
            role = RoleModel(**role_data)
            session.add(role)
            await session.commit()
            return role

    async def update_role(self, role_id: str, update_data: dict):
        async with self.get_session() as session:
            stmt = select(RoleModel).filter_by(role_id=role_id)
            res = await session.execute(stmt)
            role = res.scalars().first()
            if role:
                for k, v in update_data.items():
                    setattr(role, k, v)
                await session.commit()
                return role
            return None

    async def delete_role(self, role_id: str):
        async with self.get_session() as session:
            stmt = select(RoleModel).filter_by(role_id=role_id)
            res = await session.execute(stmt)
            role = res.scalars().first()
            if role:
                await session.delete(role)
                # Supprimer les permissions liées au rôle
                from sqlalchemy import delete as sqla_delete
                stmt_p = sqla_delete(RolePermissionModel).where(RolePermissionModel.role_id == role_id)
                await session.execute(stmt_p)
                # Supprimer l'association utilisateur-rôle
                stmt_u = sqla_delete(UserRoleModel).where(UserRoleModel.role_id == role_id)
                await session.execute(stmt_u)
                
                await session.commit()
                return True
            return False

    async def get_all_permissions(self):
        async with self.get_session() as session:
            stmt = select(PermissionModel).filter_by(is_active=True).order_by(PermissionModel.module_name, PermissionModel.resource_name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_role_permissions(self, role_id: str):
        async with self.get_session() as session:
            stmt = select(RolePermissionModel.permission_id).where(RolePermissionModel.role_id == role_id)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def set_role_permissions(self, role_id: str, permission_ids: list[str]):
        async with self.get_session() as session:
            from sqlalchemy import delete as sqla_delete
            # Supprimer les anciennes permissions
            stmt_del = sqla_delete(RolePermissionModel).where(RolePermissionModel.role_id == role_id)
            await session.execute(stmt_del)
            # Ajouter les nouvelles
            for p_id in permission_ids:
                rp = RolePermissionModel(role_id=role_id, permission_id=p_id)
                session.add(rp)
            await session.commit()

    async def get_user_roles(self, user_id: str):
        async with self.get_session() as session:
            stmt = select(UserRoleModel.role_id).where(UserRoleModel.user_id == user_id)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_roles_for_users(self, user_ids: list[str]) -> dict[str, list[str]]:
        """Charge en une seule requête SQL les rôles de plusieurs utilisateurs (élimine le N+1)."""
        if not user_ids:
            return {}
        async with self.get_session() as session:
            stmt = select(UserRoleModel.user_id, UserRoleModel.role_id).where(
                UserRoleModel.user_id.in_(user_ids)
            )
            res = await session.execute(stmt)
            mapping: dict[str, list[str]] = {uid: [] for uid in user_ids}
            for uid, rid in res.all():
                mapping.setdefault(uid, []).append(rid)
            return mapping

    async def set_user_roles(self, user_id: str, role_ids: list[str]):
        async with self.get_session() as session:
            from sqlalchemy import delete as sqla_delete
            stmt_del = sqla_delete(UserRoleModel).where(UserRoleModel.user_id == user_id)
            await session.execute(stmt_del)
            for r_id in role_ids:
                ur = UserRoleModel(user_id=user_id, role_id=r_id)
                session.add(ur)
            await session.commit()
