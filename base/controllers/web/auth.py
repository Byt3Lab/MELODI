import json
from core.routing.request import Request
from core.routing.response import Response
from base.services import UserService
from core.routing import Request, Response

class AuthWebController:
    @staticmethod
    async def login(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")
            
        user_service = UserService(request.module)
        error = None
        users_list = []
        choose_account = False
        selected_email = ""
        callback_url = request.query.get("callback_url") or request.form.get("callback_url")

        if request.method == "POST":
            form = request.form
            username = form.get("username")
            password = form.get("password")
            
            # If the user selected an account from the choice list
            account_choice = form.get("account_choice")
            if account_choice:
                username = account_choice

            # Check if username is an email address
            if "@" in username:
                from base.repositories.user_repository import UserRepository
                user_repo = UserRepository(request.module)
                
                # Fetch verified users associated with this email
                verified_users = await user_repo.get_users_by_email(username, verified_only=True)
                
                if not verified_users:
                    # Check if there are any users at all (verified or not) for this email to return the correct error message
                    users = await user_repo.get_users_by_email(username, verified_only=False)
                    if users:
                        error = "Cette adresse email n'est pas vérifiée. Vous ne pouvez pas vous connecter avec."
                    else:
                        error = "Identifiants ou mot de passe invalides."
                    return await response.render_template("login", error=error)
                
                if len(verified_users) > 1 and not account_choice:
                    choose_account = True
                    users_list = [u.username for u in verified_users]
                    selected_email = username
                    return await response.render_template("login", choose_account=choose_account, users_list=users_list, selected_email=selected_email, callback_url=callback_url)
                
                if len(verified_users) == 1:
                    username = verified_users[0].username

            user_has_auth = await user_service.authenticate(username=username, password=password)

            if user_has_auth:
                if response.set_session("user_payload", json.dumps(user_has_auth)):
                    redirect_url = callback_url if callback_url else "/admin/base"
                    return response.redirect(redirect_url)
            else:
                error = "Identifiants ou mot de passe invalides."

        return await response.render_template("login", error=error, callback_url=callback_url)

    @staticmethod
    async def register(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")
        return await response.render_template("register")

    @staticmethod
    async def forget_password(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")
        return await response.render_template("forget_password")

    @staticmethod
    async def reset_password(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")
            
        error = None
        success = None
        
        if request.method == "POST":
            form = request.form
            username = form.get("username")
            code = form.get("code")
            new_password = form.get("new_password")
            confirm_password = form.get("confirm_password")
            
            if not username or not code or not new_password or not confirm_password:
                error = "Veuillez remplir tous les champs."
            elif new_password != confirm_password:
                error = "Les mots de passe ne correspondent pas."
            elif len(code) < 4:
                error = "Code de validation invalide."
            else:
                from base.repositories.user_repository import UserRepository
                from core.utils.password import hash_password
                
                user_repo = UserRepository(request.module)
                user = await user_repo.get_user_by_username_or_email(username)
                
                if not user:
                    error = "Aucun utilisateur trouvé avec cet identifiant/email."
                else:
                    async with user_repo.get_session() as session:
                        from base.models.user_model import UserModel
                        from core.orm import select
                        stmt = select(UserModel).filter_by(user_id=user.user_id)
                        res = await session.execute(stmt)
                        u = res.scalars().first()
                        if u:
                            u.password = hash_password(new_password)
                            await session.commit()
                            success = "Votre mot de passe a été réinitialisé avec succès !"
                        else:
                            error = "Une erreur est survenue lors de la réinitialisation."
                            
        return await response.render_template("reset_password", error=error, success=success)

    @staticmethod
    async def logout(request: Request, response: Response):
        response.delete_session("user_payload")
        return response.redirect("/admin/login")

    @staticmethod
    async def install(request: Request, response: Response):
        response.set_session("install_progress", 0)
        return await response.render_template("install/install")

    @staticmethod
    async def install_step1(request: Request, response: Response):
        if response.session.get("install_progress", -1) < 0:
            return response.redirect("/install")
        response.set_session("install_progress", 1)
        return await response.render_template("install/step1")

    @staticmethod
    async def install_step2(request: Request, response: Response):
        if response.session.get("install_progress", -1) < 1:
            return response.redirect("/install/step1")
        response.set_session("install_progress", 2)
        return await response.render_template("install/step2")

    @staticmethod
    async def install_step3(request: Request, response: Response):
        if response.session.get("install_progress", -1) < 2:
            return response.redirect("/install/step2")
        if not response.session.get("db_verified"):
            return response.redirect("/install/step2")
        response.set_session("install_progress", 3)
        return await response.render_template("install/step3")

    @staticmethod
    async def install_step4(request: Request, response: Response):
        progress = response.session.get("install_progress", -1)
        if progress < 2:
            return response.redirect("/install/step2")
        if progress == 2 and not response.session.get("db_verified"):
            return response.redirect("/install/step2")
        response.set_session("install_progress", 4)
        return await response.render_template("install/step4")

    @staticmethod
    async def install_finish(request: Request, response: Response):
        if response.session.get("install_progress", -1) < 4:
            return response.redirect("/install/step4")
        return await response.render_template("install/finish")
