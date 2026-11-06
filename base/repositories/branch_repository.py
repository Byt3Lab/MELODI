from core.db import Repository
from base.models.branch_model import BranchModel, UserBranchModel
from core.orm import select
from sqlalchemy import delete as sqla_delete

class BranchRepository(Repository):
    async def get_all_branches(self, filters: dict | None = None):
        from sqlalchemy.orm import joinedload
        from base.models.branch_model import BranchCategoryModel
        from base.models.geo_model import CityModel, RegionModel
        from sqlalchemy import or_

        async with self.get_session() as session:
            stmt = select(BranchModel).options(
                joinedload(BranchModel.categories),
                joinedload(BranchModel.currency)
            )
            
            if filters:
                if filters.get("search"):
                    search_val = f"%{filters['search'].lower()}%"
                    stmt = stmt.where(
                        (BranchModel.name.ilike(search_val)) |
                        (BranchModel.description.ilike(search_val)) |
                        (BranchModel.code.ilike(search_val))
                    )
                if filters.get("type"):
                    stmt = stmt.join(BranchModel.categories).where(BranchCategoryModel.slug == filters["type"])
                if filters.get("status"):
                    is_active = (filters["status"] == "active")
                    stmt = stmt.where(BranchModel.is_active == is_active)

                has_country = bool(filters.get("country_id") or filters.get("country"))
                has_region = bool(filters.get("region_id") or filters.get("region"))
                has_city = bool(filters.get("city_id") or filters.get("city"))

                if has_country or has_region or has_city:
                    stmt = stmt.outerjoin(BranchModel.city_ref).outerjoin(CityModel.region)

                    if has_country:
                        c_val = filters.get("country_id") or filters.get("country")
                        stmt = stmt.where(
                            or_(
                                BranchModel.country.ilike(c_val),
                                RegionModel.country_id == c_val,
                                RegionModel.country_id.ilike(c_val)
                            )
                        )
                    if has_region:
                        r_val = filters.get("region_id") or filters.get("region")
                        stmt = stmt.where(
                            or_(
                                BranchModel.state.ilike(r_val),
                                CityModel.region_id == r_val,
                                RegionModel.id == r_val
                            )
                        )
                    if has_city:
                        ci_val = filters.get("city_id") or filters.get("city")
                        stmt = stmt.where(
                            or_(
                                BranchModel.city_id == ci_val,
                                BranchModel.city.ilike(ci_val),
                                CityModel.id == ci_val
                            )
                        )

                if filters.get("currency"):
                    stmt = stmt.where(BranchModel.currency_code == filters["currency"])
                    
            stmt = stmt.order_by(BranchModel.name)
            res = await session.execute(stmt)
            return list(res.unique().scalars().all())

    async def get_branch_by_id(self, branch_id: str):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(BranchModel).options(
                joinedload(BranchModel.categories),
                joinedload(BranchModel.currency)
            ).filter_by(branch_id=branch_id)
            res = await session.execute(stmt)
            return res.unique().scalars().first()

    async def create_branch(self, data: dict, selected_types: list[str] | None = None):
        from base.models.branch_model import BranchCategoryModel
        async with self.get_session() as session:
            b = BranchModel(**data)
            if selected_types:
                c_stmt = select(BranchCategoryModel).filter(BranchCategoryModel.slug.in_(selected_types))
                c_res = await session.execute(c_stmt)
                categories = list(c_res.scalars().all())
                b.categories = categories
            session.add(b)
            await session.commit()
            return b

    async def update_branch(self, branch_id: str, data: dict, selected_types: list[str] | None = None):
        from base.models.branch_model import BranchCategoryModel
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(BranchModel).options(joinedload(BranchModel.categories)).filter_by(branch_id=branch_id)
            res = await session.execute(stmt)
            b = res.unique().scalars().first()
            if b:
                for k, v in data.items():
                    setattr(b, k, v)
                if selected_types is not None:
                    c_stmt = select(BranchCategoryModel).filter(BranchCategoryModel.slug.in_(selected_types))
                    c_res = await session.execute(c_stmt)
                    categories = list(c_res.scalars().all())
                    b.categories = categories
                await session.commit()
                return b
            return None

    async def delete_branch(self, branch_id: str):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(BranchModel).options(joinedload(BranchModel.categories)).filter_by(branch_id=branch_id)
            res = await session.execute(stmt)
            b = res.unique().scalars().first()
            if b:
                await session.delete(b)
                # Supprimer les affectations associées
                await session.execute(sqla_delete(UserBranchModel).where(UserBranchModel.branch_id == branch_id))
                await session.commit()
                return True
            return False

    async def get_user_branches(self, user_id: str):
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(UserBranchModel).options(joinedload(UserBranchModel.branch)).filter_by(user_id=user_id)
            res = await session.execute(stmt)
            return list(res.unique().scalars().all())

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

    async def get_branch_users(self, branch_id: str):
        from base.models import UserModel
        from base.models.branch_model import UserBranchModel
        from sqlalchemy.orm import joinedload
        async with self.get_session() as session:
            stmt = select(UserModel).options(joinedload(UserModel.contact)).outerjoin(
                UserBranchModel, UserBranchModel.user_id == UserModel.user_id
            ).filter(
                (UserBranchModel.branch_id == branch_id) | (UserModel.is_sudo == True)
            )
            res = await session.execute(stmt)
            return list(res.unique().scalars().all())

    async def add_user_to_branch(self, user_id: str, branch_id: str, is_default: bool = False):
        from base.models.branch_model import UserBranchModel
        async with self.get_session() as session:
            stmt = select(UserBranchModel).filter_by(user_id=user_id, branch_id=branch_id)
            existing = (await session.execute(stmt)).scalar_one_or_none()
            if not existing:
                ub = UserBranchModel(user_id=user_id, branch_id=branch_id, is_default=is_default)
                session.add(ub)
                await session.commit()

    async def remove_user_from_branch(self, user_id: str, branch_id: str):
        from base.models.branch_model import UserBranchModel
        async with self.get_session() as session:
            await session.execute(
                sqla_delete(UserBranchModel).where(
                    UserBranchModel.user_id == user_id,
                    UserBranchModel.branch_id == branch_id
                )
            )
            await session.commit()

