from core.db import Repository
from base.models.contact_model import ContactModel, ContactAddressModel, ContactChannelModel, ContactCategoryModel, ContactCategoryRel
from core.orm import select

class ContactRepository(Repository):
    async def get_all_contacts(self):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(ContactModel).options(joinedload(ContactModel.user)).order_by(ContactModel.first_name)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def get_contact_by_id(self, contact_id: str):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(ContactModel).options(joinedload(ContactModel.user)).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            return res.scalars().first()

    async def create_contact(self, data: dict):
        async with self.get_session() as session:
            if "type" in data:
                c_type = data.pop("type")
                data["is_person"] = (c_type == "person")
            c = ContactModel(**data)
            session.add(c)
            await session.commit()
            return c

    async def update_contact(self, contact_id: str, data: dict):
        async with self.get_session() as session:
            stmt = select(ContactModel).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            c = res.scalars().first()
            if c:
                if "type" in data:
                    c_type = data.pop("type")
                    data["is_person"] = (c_type == "person")
                for k, v in data.items():
                    setattr(c, k, v)
                await session.commit()
                return c
            return None

    async def delete_contact(self, contact_id: str):
        async with self.get_session() as session:
            stmt = select(ContactModel).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            c = res.scalars().first()
            if c:
                await session.delete(c)
                from sqlalchemy import delete as sqla_delete
                await session.execute(sqla_delete(ContactAddressModel).where(ContactAddressModel.contact_id == contact_id))
                await session.execute(sqla_delete(ContactChannelModel).where(ContactChannelModel.contact_id == contact_id))
                await session.execute(sqla_delete(ContactCategoryRel).where(ContactCategoryRel.contact_id == contact_id))
                await session.commit()
                return True
            return False

    async def get_contact_addresses(self, contact_id: str):
        async with self.get_session() as session:
            stmt = select(ContactAddressModel).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def create_address(self, data: dict):
        async with self.get_session() as session:
            addr = ContactAddressModel(**data)
            session.add(addr)
            await session.commit()
            return addr

    async def get_contact_channels(self, contact_id: str):
        async with self.get_session() as session:
            stmt = select(ContactChannelModel).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def create_channel(self, data: dict):
        async with self.get_session() as session:
            chan = ContactChannelModel(**data)
            session.add(chan)
            await session.commit()
            return chan

    async def get_all_categories(self):
        async with self.get_session() as session:
            stmt = select(ContactCategoryModel)
            res = await session.execute(stmt)
            return list(res.scalars().all())

    async def create_category(self, data: dict):
        async with self.get_session() as session:
            cat = ContactCategoryModel(**data)
            session.add(cat)
            await session.commit()
            return cat
