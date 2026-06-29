from base.models.contact_model import ContactModel, ContactAddressModel, ContactChannelModel, ContactCategoryModel, ContactCategoryRel
from base.models.branch_model import BranchModel, UserBranchModel

async def migrate(options):
    migration = options["migration"]
    app = migration.app
    # Création de toutes les nouvelles tables via l'ORM
    await app.db.create_all([
        ContactModel,
        ContactAddressModel,
        ContactChannelModel,
        ContactCategoryModel,
        ContactCategoryRel,
        BranchModel,
        UserBranchModel
    ])
    return True
