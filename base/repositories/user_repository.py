from core.db import Repository
from base.models import UserModel
from core.orm import select, func, or_

class UserRepository(Repository):
    async def _attach_contacts(self, session, users: list[UserModel]) -> None:
        contact_ids = [u.contact_id for u in users if u.contact_id]
        if not contact_ids:
            return
        try:
            from modules.melodi_contacts.models.contact_model import ContactModel
            from sqlalchemy.orm import joinedload
            stmt = select(ContactModel).where(ContactModel.contact_id.in_(contact_ids)).options(joinedload(ContactModel.companies))
            res = await session.execute(stmt)
            contacts_map = {c.contact_id: c for c in res.unique().scalars().all()}
            for u in users:
                if u.contact_id in contacts_map:
                    u.contact = contacts_map[u.contact_id]
        except Exception:
            pass

    async def get_all_users(self, filter: None | dict = None, limit: int = 30, offset: int = 0, count: bool = False):
        async with self.get_session() as session:
            if count:
                stmt = select(func.count()).select_from(UserModel)
                result = await session.execute(stmt)
                return result.scalar()
            
            stmt = select(UserModel).limit(limit).offset(offset)
            result = await session.execute(stmt)
            users = list(result.unique().scalars().all())
            await self._attach_contacts(session, users)
            return users

    async def create_user(self, user_data: dict):
        async with self.get_session() as session:
            # Par défaut, un utilisateur est humain (is_person=True)
            is_person = user_data.get("is_person", True)
            user_data["is_person"] = is_person

            # Un super-administrateur ne peut être un utilisateur différent de humain
            if user_data.get("is_sudo") and not is_person:
                raise ValueError("Un super-administrateur doit être un utilisateur humain.")

            email = user_data.pop("email", None)
            first_name = user_data.pop("first_name", None)
            last_name = user_data.pop("last_name", None)
            
            contact_id = user_data.get("contact_id")
            
            # Si c'est un humain, il doit obligatoirement avoir un contact
            if is_person:
                if not contact_id and not (email or first_name or last_name):
                    raise ValueError("Un utilisateur humain (is_person=True) doit obligatoirement être associé à un contact.")
                
            # Création automatique du contact si des infos sont fournies
            if not contact_id and (email or first_name or last_name):
                try:
                    from modules.melodi_contacts.models.contact_model import ContactModel
                    from core.utils.generate import gen_id_by_uuid4
                    contact_id = gen_id_by_uuid4(prefix="contact_")
                    contact = ContactModel(
                        contact_id=contact_id,
                        is_person=True,  # C'est un individu humain
                        first_name=first_name,
                        last_name=last_name,
                        email=email
                    )
                    session.add(contact)
                    await session.flush()
                except Exception:
                    pass
                
            user_data["contact_id"] = contact_id
            
            user = UserModel(**user_data)
            session.add(user)
            await session.commit()
            return user
    
    async def get_user_by_username(self, username: str):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(username=username)
            result = await session.execute(stmt)
            user = result.scalars().first()
            if user:
                await self._attach_contacts(session, [user])
            return user
        
    async def get_user_by_email(self, email: str):
        async with self.get_session() as session:
            try:
                from modules.melodi_contacts.models.contact_model import ContactModel
                stmt_c = select(ContactModel).filter_by(email=email)
                res_c = await session.execute(stmt_c)
                contact = res_c.scalars().first()
                if contact:
                    stmt = select(UserModel).filter_by(contact_id=contact.contact_id)
                    user = (await session.execute(stmt)).scalars().first()
                    if user:
                        user.contact = contact
                        return user
            except Exception:
                pass
            return None

    async def get_users_by_email(self, email: str, verified_only: bool = False):
        async with self.get_session() as session:
            try:
                from modules.melodi_contacts.models.contact_model import ContactModel
                stmt_c = select(ContactModel).filter_by(email=email)
                if verified_only:
                    stmt_c = stmt_c.filter(ContactModel.is_email_verified == True)
                contacts = list((await session.execute(stmt_c)).scalars().all())
                if not contacts:
                    return []
                contacts_map = {c.contact_id: c for c in contacts}
                stmt = select(UserModel).where(UserModel.contact_id.in_(list(contacts_map.keys())))
                users = list((await session.execute(stmt)).scalars().all())
                for u in users:
                    u.contact = contacts_map.get(u.contact_id)
                return users
            except Exception:
                return []
    
    async def get_user_by_id(self, user_id: str):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(user_id=user_id)
            result = await session.execute(stmt)
            user = result.scalars().first()
            if user:
                await self._attach_contacts(session, [user])
            return user

    async def get_user_by_username_or_email(self, username: str):
        user = await self.get_user_by_username(username)
        if not user:
            user = await self.get_user_by_email(username)
        return user
            
    async def delete_user(self, user_id: str):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(user_id=user_id)
            result = await session.execute(stmt)
            user = result.scalars().first()
            
            if user:
                from base.config import BaseTables
                from sqlalchemy import text
                await session.execute(text(f"DELETE FROM {BaseTables.USER_BRANCHES} WHERE user_id = :user_id"), {"user_id": user_id})
                await session.execute(text(f"DELETE FROM {BaseTables.USER_ROLES} WHERE user_id = :user_id"), {"user_id": user_id})
                
                await session.delete(user)
                await session.commit()
                return True
            return False
        
    async def update_user(self, user_id: str, update_data: dict):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(user_id=user_id)
            result = await session.execute(stmt)
            user = result.scalars().first()
            
            if user:
                is_sudo = update_data.get("is_sudo", user.is_sudo)
                is_person = update_data.get("is_person", user.is_person)
                if is_sudo and not is_person:
                    raise ValueError("Un super-administrateur doit être un utilisateur humain.")

                for key, value in update_data.items():
                    setattr(user, key, value)
                await session.commit()
                return user
            return None
        
    async def activate_user(self, user_id: str):
        return await self.update_user(user_id, {"is_active": True})
    
    async def deactivate_user(self, user_id: str):
        return await self.update_user(user_id, {"is_active": False})
    
    async def set_user_sudo(self, user_id: str, is_sudo: bool):
        return await self.update_user(user_id, {"is_sudo": is_sudo})
    
    async def count_users(self, filter: None | dict = None):
        return await self.get_all_users(filter=filter, count=True)
    
    async def search_users(self, query: str, limit: int = 30, offset: int = 0):
        async with self.get_session() as session:
            stmt = select(UserModel).filter(UserModel.username.ilike(f"%{query}%")).limit(limit).offset(offset)
            users = list((await session.execute(stmt)).scalars().all())
            try:
                from modules.melodi_contacts.models.contact_model import ContactModel
                stmt_c = select(ContactModel).filter(
                    (ContactModel.email.ilike(f"%{query}%")) |
                    (ContactModel.first_name.ilike(f"%{query}%")) |
                    (ContactModel.last_name.ilike(f"%{query}%"))
                ).limit(limit)
                matched_contacts = list((await session.execute(stmt_c)).scalars().all())
                c_ids = [c.contact_id for c in matched_contacts]
                if c_ids:
                    existing_ids = {u.user_id for u in users}
                    stmt_u = select(UserModel).where(UserModel.contact_id.in_(c_ids))
                    more_users = list((await session.execute(stmt_u)).scalars().all())
                    for mu in more_users:
                        if mu.user_id not in existing_ids:
                            users.append(mu)
            except Exception:
                pass
            await self._attach_contacts(session, users)
            return users[:limit]
        
    async def user_sudo_exists(self):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(is_sudo=True)
            result = await session.execute(stmt)
            return result.scalars().first() is not None
