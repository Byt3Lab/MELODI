from core.db import Repository
from base.models.branch_model import BranchModel, UserBranchModel
from core.orm import select
from sqlalchemy import delete as sqla_delete

class BranchRepository(Repository):
    async def get_all_branches(self):
        async with self.get_session() as session:
            stmt = select(BranchModel).order_by(BranchModel.name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_branch_by_id(self, branch_id: str):
        async with self.get_session() as session:
            stmt = select(BranchModel).filter_by(branch_id=branch_id)
            res = await session.execute(stmt)
            return res.scalars().first()

    async def create_branch(self, data: dict):
        async with self.get_session() as session:
            b = BranchModel(**data)
            session.add(b)
            await session.commit()
            return b

    async def update_branch(self, branch_id: str, data: dict):
        async with self.get_session() as session:
            stmt = select(BranchModel).filter_by(branch_id=branch_id)
            res = await session.execute(stmt)
            b = res.scalars().first()
            if b:
                for k, v in data.items():
                    setattr(b, k, v)
                await session.commit()
                return b
            return None

    async def delete_branch(self, branch_id: str):
        async with self.get_session() as session:
            stmt = select(BranchModel).filter_by(branch_id=branch_id)
            res = await session.execute(stmt)
            b = res.scalars().first()
            if b:
                await session.delete(b)
                # Supprimer les affectations associées
                await session.execute(sqla_delete(UserBranchModel).where(UserBranchModel.branch_id == branch_id))
                await session.commit()
                return True
            return False

    async def get_user_branches(self, user_id: str):
        async with self.get_session() as session:
            stmt = select(UserBranchModel).filter_by(user_id=user_id)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def set_user_branches(self, user_id: str, branch_ids: list[str], default_branch_id: str | None = None):
        async with self.get_session() as session:
            # 1. Supprimer les anciennes affectations
            await session.execute(sqla_delete(UserBranchModel).where(UserBranchModel.user_id == user_id))
            
            # 2. Insérer les nouvelles affectations
            for bid in branch_ids:
                is_default = (bid == default_branch_id)
                ub = UserBranchModel(user_id=user_id, branch_id=bid, is_default=is_default)
                session.add(ub)
            
            await session.commit()
