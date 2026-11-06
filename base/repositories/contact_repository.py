import uuid
from core.db import Repository
from base.models.contact_model import ContactModel, ContactAddressModel, ContactChannelModel, ContactCategoryModel, ContactCategoryRel
from core.orm import select

class ContactRepository(Repository):
    async def get_all_contacts(self):
        from sqlalchemy.orm import joinedload
        from sqlalchemy import func
        async with self.get_session() as session:
            stmt = select(ContactModel).options(
                joinedload(ContactModel.user),
                joinedload(ContactModel.categories),
                joinedload(ContactModel.companies)
            ).order_by(func.coalesce(ContactModel.first_name, ContactModel.company_name, ''))
            res = await session.execute(stmt)
            return list(res.unique().scalars().all())

    async def get_contact_by_id(self, contact_id: str):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(ContactModel).options(
                joinedload(ContactModel.user),
                joinedload(ContactModel.categories),
                joinedload(ContactModel.companies),
                joinedload(ContactModel.employees),
                joinedload(ContactModel.addresses),
                joinedload(ContactModel.channels)
            ).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            return res.unique().scalars().first()

    async def create_contact(self, data: dict):
        async with self.get_session() as session:
            c_type = data.pop("type", "person")
            data["is_person"] = (c_type == "person")
            
            # Gérer le nom de contact (le split en prénom/nom ou raison sociale)
            if "name" in data:
                full_name = data.pop("name") or ""
                if data["is_person"]:
                    parts = full_name.split(" ", 1)
                    data["first_name"] = parts[0]
                    data["last_name"] = parts[1] if len(parts) > 1 else ""
                else:
                    data["company_name"] = full_name
            
            # Extraire les rôles, adresses et canaux avant le filtrage
            roles_str = data.pop("roles", "")
            company_ids = data.pop("company_ids", [])
            addresses_list = data.pop("addresses", [])
            channels_list = data.pop("channels", [])
            
            # Ne garder que les colonnes valides pour le modèle
            valid_keys = ContactModel.__mapper__.columns.keys()
            filtered_data = {k: v for k, v in data.items() if k in valid_keys}
            
            c = ContactModel(**filtered_data)
            
            # Associer les catégories
            if roles_str:
                slugs = [s.strip() for s in roles_str.split(",") if s.strip()]
                stmt_cats = select(ContactCategoryModel).where(ContactCategoryModel.slug.in_(slugs))
                cats_res = await session.execute(stmt_cats)
                c.categories = list(cats_res.scalars().all())
                
            # Associer les entreprises
            if company_ids:
                stmt_comps = select(ContactModel).where(ContactModel.contact_id.in_(company_ids))
                comps_res = await session.execute(stmt_comps)
                c.companies = list(comps_res.scalars().all())
                
            session.add(c)

            # Associer les adresses
            valid_addr_keys = ContactAddressModel.__mapper__.columns.keys()
            for addr_data in addresses_list:
                if not addr_data or (not addr_data.get("type") and not addr_data.get("street") and not addr_data.get("city")):
                    continue
                addr_dict = dict(addr_data)
                addr_dict["contact_id"] = c.contact_id
                if not addr_dict.get("address_id"):
                    addr_dict["address_id"] = str(uuid.uuid4())
                clean_addr = {k: v for k, v in addr_dict.items() if k in valid_addr_keys}
                session.add(ContactAddressModel(**clean_addr))

            # Associer les canaux de communication
            valid_chan_keys = ContactChannelModel.__mapper__.columns.keys()
            for chan_data in channels_list:
                if not chan_data or (not chan_data.get("type") and not chan_data.get("value")):
                    continue
                chan_dict = dict(chan_data)
                chan_dict["contact_id"] = c.contact_id
                if not chan_dict.get("channel_id"):
                    chan_dict["channel_id"] = str(uuid.uuid4())
                clean_chan = {k: v for k, v in chan_dict.items() if k in valid_chan_keys}
                session.add(ContactChannelModel(**clean_chan))
                
            await session.commit()
            return c

    async def update_contact(self, contact_id: str, data: dict):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(ContactModel).options(
                joinedload(ContactModel.categories),
                joinedload(ContactModel.companies)
            ).filter_by(contact_id=contact_id)
            res = await session.execute(stmt)
            c = res.unique().scalars().first()
            if c:
                c_type = data.pop("type", "person")
                data["is_person"] = (c_type == "person")
                
                # Gérer le nom de contact (le split en prénom/nom ou raison sociale)
                if "name" in data:
                    full_name = data.pop("name") or ""
                    if data["is_person"]:
                        parts = full_name.split(" ", 1)
                        data["first_name"] = parts[0]
                        data["last_name"] = parts[1] if len(parts) > 1 else ""
                        data["company_name"] = None
                    else:
                        data["company_name"] = full_name
                        data["first_name"] = None
                        data["last_name"] = None
                
                roles_str = data.pop("roles", "")
                company_ids = data.pop("company_ids", [])
                addresses_list = data.pop("addresses", [])
                channels_list = data.pop("channels", [])
                
                valid_keys = ContactModel.__mapper__.columns.keys()
                filtered_data = {k: v for k, v in data.items() if k in valid_keys}
                
                for k, v in filtered_data.items():
                    setattr(c, k, v)
                    
                # Mettre à jour les catégories
                if roles_str:
                    slugs = [s.strip() for s in roles_str.split(",") if s.strip()]
                    stmt_cats = select(ContactCategoryModel).where(ContactCategoryModel.slug.in_(slugs))
                    cats_res = await session.execute(stmt_cats)
                    c.categories = list(cats_res.scalars().all())
                else:
                    c.categories = []
                    
                # Mettre à jour les entreprises
                if company_ids:
                    stmt_comps = select(ContactModel).where(ContactModel.contact_id.in_(company_ids))
                    comps_res = await session.execute(stmt_comps)
                    c.companies = list(comps_res.scalars().all())
                else:
                    c.companies = []

                # Mettre à jour les adresses
                from sqlalchemy import delete as sqla_delete
                await session.execute(sqla_delete(ContactAddressModel).where(ContactAddressModel.contact_id == contact_id))
                valid_addr_keys = ContactAddressModel.__mapper__.columns.keys()
                for addr_data in addresses_list:
                    if not addr_data or (not addr_data.get("type") and not addr_data.get("street") and not addr_data.get("city")):
                        continue
                    addr_dict = dict(addr_data)
                    addr_dict["contact_id"] = contact_id
                    if not addr_dict.get("address_id"):
                        addr_dict["address_id"] = str(uuid.uuid4())
                    clean_addr = {k: v for k, v in addr_dict.items() if k in valid_addr_keys}
                    session.add(ContactAddressModel(**clean_addr))

                # Mettre à jour les canaux de communication
                await session.execute(sqla_delete(ContactChannelModel).where(ContactChannelModel.contact_id == contact_id))
                valid_chan_keys = ContactChannelModel.__mapper__.columns.keys()
                for chan_data in channels_list:
                    if not chan_data or (not chan_data.get("type") and not chan_data.get("value")):
                        continue
                    chan_dict = dict(chan_data)
                    chan_dict["contact_id"] = contact_id
                    if not chan_dict.get("channel_id"):
                        chan_dict["channel_id"] = str(uuid.uuid4())
                    clean_chan = {k: v for k, v in chan_dict.items() if k in valid_chan_keys}
                    session.add(ContactChannelModel(**clean_chan))
                    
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
