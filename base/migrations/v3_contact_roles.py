from base.models.contact_model import ContactModel
from core.orm import select

async def migrate(options):
    migration = options["migration"]
    session = migration.current_session
    
    try:
        # Run ALTER TABLE first so column exists before we query the ORM model
        await migration.execute_safe_query("ALTER TABLE ml_base_contacts ADD COLUMN IF NOT EXISTS roles VARCHAR(1000) DEFAULT '';", query_type="write")
        
        stmt = select(ContactModel)
        res = await session.execute(stmt)
        contacts = res.scalars().all()
        for c in contacts:
            roles = []
            if getattr(c, "is_customer", False):
                roles.append("client")
            if getattr(c, "is_supplier", False):
                roles.append("fournisseur")
            if getattr(c, "is_employee", False):
                roles.append("employee")
            if getattr(c, "is_user", False):
                roles.append("user")
            
            c.roles = ",".join(roles)
    except Exception as e:
        print(f"Error during v3_contact_roles migration: {e}")
        return False
    return True
