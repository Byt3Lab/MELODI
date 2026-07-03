from core.db import Repository
from base.models.smtp_model import SmtpAccountModel
from core.orm import select
from sqlalchemy import func

class SmtpRepository(Repository):
    async def get_all_accounts(self):
        async with self.get_session() as session:
            stmt = select(SmtpAccountModel).order_by(SmtpAccountModel.created_at)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_active_accounts(self):
        async with self.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(is_active=True).order_by(SmtpAccountModel.created_at)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_account_by_id(self, smtp_id: str):
        async with self.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(smtp_id=smtp_id)
            res = await session.execute(stmt)
            return res.scalars().first()

    async def create_account(self, data: dict):
        async with self.get_session() as session:
            count_stmt = select(func.count()).select_from(SmtpAccountModel)
            count_res = await session.execute(count_stmt)
            if count_res.scalar() >= 10:
                raise ValueError("Limite de 10 comptes SMTP atteinte.")
            
            acc = SmtpAccountModel(**data)
            session.add(acc)
            await session.commit()
            return acc

    async def update_account(self, smtp_id: str, data: dict):
        async with self.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(smtp_id=smtp_id)
            res = await session.execute(stmt)
            acc = res.scalars().first()
            if acc:
                for k, v in data.items():
                    setattr(acc, k, v)
                await session.commit()
                return acc
            return None

    async def delete_account(self, smtp_id: str):
        async with self.get_session() as session:
            stmt = select(SmtpAccountModel).filter_by(smtp_id=smtp_id)
            res = await session.execute(stmt)
            acc = res.scalars().first()
            if acc:
                await session.delete(acc)
                await session.commit()
                return True
            return False
