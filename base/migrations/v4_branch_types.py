from base.models.branch_model import BranchModel
from core.orm import select

async def migrate(options):
    migration = options["migration"]
    session = migration.current_session
    
    try:
        # Run ALTER TABLE first so column exists before we query the ORM model
        await migration.execute_safe_query("ALTER TABLE ml_base_company_branches ADD COLUMN IF NOT EXISTS types VARCHAR(1000) DEFAULT '';", query_type="write")
        
        stmt = select(BranchModel)
        res = await session.execute(stmt)
        branches = res.scalars().all()
        for b in branches:
            if b.type and not b.types:
                b.types = b.type
    except Exception as e:
        print(f"Error during v4_branch_types migration: {e}")
        return False
    return True
