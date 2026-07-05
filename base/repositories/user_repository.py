from core.db import Repository
from base.models import UserModel
from core.orm import select, func, or_
from sqlalchemy.orm import joinedload

class UserRepository(Repository):
    async def get_all_users(self, filter:None|dict=None, limit: int = 30, offset: int = 0, count: bool = False):
        async with self.get_session() as session:
            if count:
                stmt = select(func.count()).select_from(UserModel)
                result = await session.execute(stmt)
                return result.scalar()
            
            from base.models.contact_model import ContactModel
            stmt = select(UserModel).options(joinedload(UserModel.contact).joinedload(ContactModel.companies))
            if filter:
                pass  # Implement filtering logic here
            
            stmt = stmt.limit(limit).offset(offset)
            result = await session.execute(stmt)
            return list(result.unique().scalars().all())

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
                from base.models.contact_model import ContactModel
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
                
            user_data["contact_id"] = contact_id
            
            user = UserModel(**user_data)
            session.add(user)
            await session.commit()
            return user
    
    async def get_user_by_username(self, username: str):
        async with self.get_session() as session:
            from base.models.contact_model import ContactModel
            stmt = select(UserModel).filter_by(username=username).options(joinedload(UserModel.contact).joinedload(ContactModel.companies))
            result = await session.execute(stmt)
            return result.unique().scalars().first()
        
    async def get_user_by_email(self, email: str):
        from base.models.contact_model import ContactModel
        async with self.get_session() as session:
            from base.models.contact_model import ContactModel
            stmt = select(UserModel).join(UserModel.contact).filter(ContactModel.email == email).options(joinedload(UserModel.contact).joinedload(ContactModel.companies))
            result = await session.execute(stmt)
            return result.unique().scalars().first()

    async def get_users_by_email(self, email: str, verified_only: bool = False):
        from base.models.contact_model import ContactModel
        async with self.get_session() as session:
            stmt = select(UserModel).join(UserModel.contact).filter(ContactModel.email == email)
            if verified_only:
                stmt = stmt.filter(ContactModel.is_email_verified == True)
            stmt = stmt.options(joinedload(UserModel.contact))
            result = await session.execute(stmt)
            return list(result.unique().scalars().all())
    
    async def get_user_by_id(self, user_id: str):
        async with self.get_session() as session:
            from base.models.contact_model import ContactModel
            stmt = select(UserModel).filter_by(user_id=user_id).options(joinedload(UserModel.contact).joinedload(ContactModel.companies))
            result = await session.execute(stmt)
            return result.unique().scalars().first()

    async def get_user_by_username_or_email(self, username: str):
        from base.models.contact_model import ContactModel
        async with self.get_session() as session:
            stmt = select(UserModel).outerjoin(UserModel.contact).where(
                or_(
                    UserModel.username == username,
                    ContactModel.email == username
                )
            ).options(joinedload(UserModel.contact).joinedload(ContactModel.companies))
            result = await session.execute(stmt)
            return result.unique().scalars().first()
            
    async def delete_user(self, user_id: str):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(user_id=user_id)
            result = await session.execute(stmt)
            user = result.scalars().first()
            
            if user:
                # Supprimer d'abord les dépendances (rôles et agences liés)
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
    
    async def count_users(self, filter:None|dict=None):
        return await self.get_all_users(filter=filter, count=True)
    
    async def search_users(self, query: str, limit: int = 30, offset: int = 0):
        from base.models.contact_model import ContactModel
        async with self.get_session() as session:
            stmt = select(UserModel).outerjoin(UserModel.contact).filter(
                (UserModel.username.ilike(f"%{query}%")) |
                (ContactModel.email.ilike(f"%{query}%")) |
                (ContactModel.first_name.ilike(f"%{query}%")) |
                (ContactModel.last_name.ilike(f"%{query}%"))
            ).options(joinedload(UserModel.contact).joinedload(ContactModel.companies)).limit(limit).offset(offset)
            
            result = await session.execute(stmt)
            return list(result.unique().scalars().all())
        
    async def user_sudo_exists(self):
        async with self.get_session() as session:
            stmt = select(UserModel).filter_by(is_sudo=True)
            result = await session.execute(stmt)
            return result.scalars().first() is not None