import json
from base.services import UserService
from core.routing import Request, Response
from core.page_builder import Page
from base.components import (
    layout_comp, login_page_comp, register_page_comp,
    forget_password_page_comp, reset_password_page_comp,
    install_page_comp, install_local_page_comp, install_step_1_page_comp, install_step_2_page_comp,
    install_step_3_page_comp, install_step_4_page_comp, install_finish_page_comp
)

class AuthWebController:
    @staticmethod
    def _resolve_page_comp(request: Request, action: str, **context):
        auth_mgr = getattr(getattr(request, "app", None), "auth_manager", None)
        if auth_mgr:
            return auth_mgr.get_auth_page(action, **context)

        default_map = {
            "login": login_page_comp,
            "register": register_page_comp,
            "forget_password": forget_password_page_comp,
            "reset_password": reset_password_page_comp,
        }
        factory = default_map.get(action, login_page_comp)
        comp = factory()
        if hasattr(comp, "update_context"):
            comp.update_context(context)
        return comp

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
            # 1. Pipeline Filter Hook : auth.before_login
            before_payload = {
                "action": "login",
                "request": request,
                "response": response,
                "form": request.form,
                "allowed": True,
                "error": None,
                "redirect": None,
                "data": {}
            }
            if hasattr(request.module, "execute_filter"):
                before_payload = await request.module.execute_filter("auth.before_login", before_payload)

            if not before_payload.get("allowed", True) or before_payload.get("error"):
                error = before_payload.get("error", "Authentification non autorisée.")
                comp = AuthWebController._resolve_page_comp(
                    request, "login",
                    error=error,
                    callback_url=callback_url,
                    choose_account=choose_account,
                    users_list=users_list,
                    selected_email=selected_email
                )
                page = Page("melodi login", layout_comp().add(comp))
                return await response.render_page(page)

            if before_payload.get("redirect"):
                return before_payload.get("redirect")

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
                    
                    comp = AuthWebController._resolve_page_comp(request, "login", error=error)
                    page = Page("melodi login", layout_comp().add(comp))
                    return await response.render_page(page)
                
                if len(verified_users) > 1 and not account_choice:
                    choose_account = True
                    users_list = [u.username for u in verified_users]
                    selected_email = username
                    
                    comp = AuthWebController._resolve_page_comp(
                        request, "login",
                        choose_account=choose_account,
                        users_list=users_list,
                        selected_email=selected_email,
                        callback_url=callback_url
                    )
                    page = Page("melodi login", layout_comp().add(comp))
                    return await response.render_page(page)
                
                if len(verified_users) == 1:
                    username = verified_users[0].username

            user_has_auth = await user_service.authenticate(username=username, password=password)

            if user_has_auth:
                redirect_url = callback_url if callback_url else "/admin/base"

                # 2. Pipeline Filter Hook : auth.after_login
                after_payload = {
                    "action": "login",
                    "request": request,
                    "response": response,
                    "user": user_has_auth,
                    "redirect_url": redirect_url,
                    "success": True,
                    "error": None,
                    "redirect": None,
                    "data": before_payload.get("data", {})
                }
                if hasattr(request.module, "execute_filter"):
                    after_payload = await request.module.execute_filter("auth.after_login", after_payload)

                if not after_payload.get("success", True) or after_payload.get("error"):
                    error = after_payload.get("error", "Connexion interrompue.")
                    comp = AuthWebController._resolve_page_comp(
                        request, "login",
                        error=error,
                        callback_url=callback_url,
                        choose_account=choose_account,
                        users_list=users_list,
                        selected_email=selected_email
                    )
                    page = Page("melodi login", layout_comp().add(comp))
                    return await response.render_page(page)

                if after_payload.get("redirect"):
                    return after_payload.get("redirect")

                final_redirect = after_payload.get("redirect_url") or redirect_url
                if response.set_session("user_payload", json.dumps(user_has_auth)):
                    return response.redirect(final_redirect)
            else:
                error = "Identifiants ou mot de passe invalides."

        comp = AuthWebController._resolve_page_comp(
            request, "login",
            error=error,
            callback_url=callback_url,
            choose_account=choose_account,
            users_list=users_list,
            selected_email=selected_email
        )
        page = Page("melodi login", layout_comp().add(comp))
        return await response.render_page(page)

    @staticmethod
    async def register(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")

        if request.method == "POST":
            # 1. Pipeline Filter Hook : auth.before_register
            before_payload = {
                "action": "register",
                "request": request,
                "response": response,
                "form": request.form,
                "allowed": True,
                "error": None,
                "redirect": None,
                "data": {}
            }
            if hasattr(request.module, "execute_filter"):
                before_payload = await request.module.execute_filter("auth.before_register", before_payload)

            if not before_payload.get("allowed", True) or before_payload.get("error"):
                comp = AuthWebController._resolve_page_comp(
                    request, "register",
                    error=before_payload.get("error", "Inscription refusée.")
                )
                page = Page("melodi register", layout_comp().add(comp))
                return await response.render_page(page)

            if before_payload.get("redirect"):
                return before_payload.get("redirect")

            # 2. Pipeline Filter Hook : auth.after_register
            after_payload = {
                "action": "register",
                "request": request,
                "response": response,
                "success": True,
                "error": None,
                "redirect_url": "/admin/login",
                "redirect": None,
                "data": before_payload.get("data", {})
            }
            if hasattr(request.module, "execute_filter"):
                after_payload = await request.module.execute_filter("auth.after_register", after_payload)

            if after_payload.get("redirect"):
                return after_payload.get("redirect")
            if after_payload.get("redirect_url"):
                return response.redirect(after_payload.get("redirect_url"))

        comp = AuthWebController._resolve_page_comp(request, "register")
        page = Page("melodi register", layout_comp().add(comp))
        return await response.render_page(page)

    @staticmethod
    async def forget_password(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")

        if request.method == "POST":
            # 1. Pipeline Filter Hook : auth.before_forget_password
            before_payload = {
                "action": "forget_password",
                "request": request,
                "response": response,
                "form": request.form,
                "allowed": True,
                "error": None,
                "redirect": None,
                "data": {}
            }
            if hasattr(request.module, "execute_filter"):
                before_payload = await request.module.execute_filter("auth.before_forget_password", before_payload)

            if not before_payload.get("allowed", True) or before_payload.get("error"):
                comp = AuthWebController._resolve_page_comp(
                    request, "forget_password",
                    error=before_payload.get("error", "Demande refusée.")
                )
                page = Page("melodi forget password", layout_comp().add(comp))
                return await response.render_page(page)

            if before_payload.get("redirect"):
                return before_payload.get("redirect")

            # 2. Pipeline Filter Hook : auth.after_forget_password
            after_payload = {
                "action": "forget_password",
                "request": request,
                "response": response,
                "success": True,
                "error": None,
                "redirect_url": "/admin/reset-password",
                "redirect": None,
                "data": before_payload.get("data", {})
            }
            if hasattr(request.module, "execute_filter"):
                after_payload = await request.module.execute_filter("auth.after_forget_password", after_payload)

            if after_payload.get("redirect"):
                return after_payload.get("redirect")
            if after_payload.get("redirect_url"):
                return response.redirect(after_payload.get("redirect_url"))

        comp = AuthWebController._resolve_page_comp(request, "forget_password")
        page = Page("melodi forget password", layout_comp().add(comp))
        return await response.render_page(page)

    @staticmethod
    async def reset_password(request: Request, response: Response):
        if response.session.get("user_payload"):
            return response.redirect("/admin")
            
        error = None
        success = None
        
        if request.method == "POST":
            # 1. Pipeline Filter Hook : auth.before_reset_password
            before_payload = {
                "action": "reset_password",
                "request": request,
                "response": response,
                "form": request.form,
                "allowed": True,
                "error": None,
                "redirect": None,
                "data": {}
            }
            if hasattr(request.module, "execute_filter"):
                before_payload = await request.module.execute_filter("auth.before_reset_password", before_payload)

            if not before_payload.get("allowed", True) or before_payload.get("error"):
                error = before_payload.get("error", "Réinitialisation non autorisée.")
                comp = AuthWebController._resolve_page_comp(request, "reset_password", error=error, success=success)
                page = Page("melodi reset password", layout_comp().add(comp))
                return await response.render_page(page)

            if before_payload.get("redirect"):
                return before_payload.get("redirect")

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

                            # 2. Pipeline Filter Hook : auth.after_reset_password
                            after_payload = {
                                "action": "reset_password",
                                "request": request,
                                "response": response,
                                "user": user,
                                "success": True,
                                "error": None,
                                "redirect_url": None,
                                "redirect": None,
                                "data": before_payload.get("data", {})
                            }
                            if hasattr(request.module, "execute_filter"):
                                after_payload = await request.module.execute_filter("auth.after_reset_password", after_payload)

                            if after_payload.get("redirect"):
                                return after_payload.get("redirect")
                        else:
                            error = "Une erreur est survenue lors de la réinitialisation."
                            
        comp = AuthWebController._resolve_page_comp(request, "reset_password", error=error, success=success)
        page = Page("melodi reset password", layout_comp().add(comp))
        return await response.render_page(page)

    @staticmethod
    async def logout(request: Request, response: Response):
        response.delete_session("user_payload")
        return response.redirect("/admin/login")

    @staticmethod
    def _render_restart_required(request, target_mode="finish_install"):
        from ...components import restart_required_page_comp
        from core.utils import get_restart_instructions
        lang = request.get_session("lang") or getattr(request.app.config, "LANG", "fr")
        context = get_restart_instructions(request.app, target_mode=target_mode, lang=lang)
        context["boot_id"] = getattr(request.app, "boot_id", "")
        return Page("melodi - redémarrage requis", layout_comp().add(restart_required_page_comp(context=context)))

    @staticmethod
    async def install(request: Request, response: Response):
        is_installed = request.app.config.is_installed() and getattr(request.app, "app_is_installed", True)
        is_finish_install = request.app.config.is_finish_install()
        booted_mode = getattr(request.app, "booted_mode", "installer")
        
        if is_installed and booted_mode != "normal":
            return await response.render_page(AuthWebController._render_restart_required(request, "normal"))
        if is_installed:
            return response.redirect("/")
        if is_finish_install and booted_mode != "finish_install":
            return await response.render_page(AuthWebController._render_restart_required(request, "finish_install"))
        if is_finish_install and booted_mode == "finish_install":
            return response.redirect("/install/finish")

        response.set_session("install_progress", 0)
        page = Page("melodi installation", layout_comp().add(install_page_comp()))
        return await response.render_page(page)

    @staticmethod
    async def install_local(request: Request, response: Response):
        is_installed = request.app.config.is_installed() and getattr(request.app, "app_is_installed", True)
        booted_mode = getattr(request.app, "booted_mode", "installer")
        if is_installed and booted_mode != "normal":
            return await response.render_page(AuthWebController._render_restart_required(request, "normal"))
        if is_installed:
            return response.redirect("/")
        from core.utils import get_restart_instructions
        lang = request.get_session("lang") or getattr(request.app.config, "LANG", "fr")
        restart_info = get_restart_instructions(request.app, target_mode="normal", lang=lang)
        context = {
            "boot_id": getattr(request.app, "boot_id", ""),
            "restart_command": restart_info.get("command", "python3 main.py"),
            "restart_subtitle": restart_info.get("subtitle", ""),
        }
        page = Page("melodi installation - serveur local", layout_comp().add(install_local_page_comp(**context)))
        return await response.render_page(page)

    @staticmethod
    async def install_step1(request: Request, response: Response):
        is_installed = request.app.config.is_installed() and getattr(request.app, "app_is_installed", True)
        is_finish_install = request.app.config.is_finish_install()
        booted_mode = getattr(request.app, "booted_mode", "installer")
        progress = response.session.get("install_progress", -1)

        if is_installed and booted_mode != "normal":
            return await response.render_page(AuthWebController._render_restart_required(request, "normal"))
        if is_installed:
            return response.redirect("/")
        if is_finish_install and booted_mode != "finish_install":
            return await response.render_page(AuthWebController._render_restart_required(request, "finish_install"))
        if is_finish_install and booted_mode == "finish_install":
            return response.redirect("/install/finish")
        if progress < 0:
            return response.redirect("/install")
        response.set_session("install_progress", 1)
        page = Page("melodi installation - étape 1", layout_comp().add(install_step_1_page_comp()))
        return await response.render_page(page)

    @staticmethod
    async def install_step2(request: Request, response: Response):
        is_installed = request.app.config.is_installed() and getattr(request.app, "app_is_installed", True)
        is_finish_install = request.app.config.is_finish_install()
        booted_mode = getattr(request.app, "booted_mode", "installer")
        progress = response.session.get("install_progress", -1)

        if is_installed and booted_mode != "normal":
            return await response.render_page(AuthWebController._render_restart_required(request, "normal"))
        if is_installed:
            return response.redirect("/")
        if is_finish_install and booted_mode != "finish_install":
            return await response.render_page(AuthWebController._render_restart_required(request, "finish_install"))
        if is_finish_install and booted_mode == "finish_install":
            return response.redirect("/install/finish")
        if progress < 1:
            return response.redirect("/install/step1")
        response.set_session("install_progress", 2)
        page = Page("melodi installation - étape 2", layout_comp().add(install_step_2_page_comp()))
        return await response.render_page(page)

    @staticmethod
    async def install_step3(request: Request, response: Response):
        is_installed = request.app.config.is_installed() and getattr(request.app, "app_is_installed", True)
        is_finish_install = request.app.config.is_finish_install()
        booted_mode = getattr(request.app, "booted_mode", "installer")
        progress = response.session.get("install_progress", -1)
        db_verified = response.session.get("db_verified")

        if is_installed and booted_mode != "normal":
            return await response.render_page(AuthWebController._render_restart_required(request, "normal"))
        if is_installed:
            return response.redirect("/")
        if is_finish_install and booted_mode != "finish_install":
            return await response.render_page(AuthWebController._render_restart_required(request, "finish_install"))
        if is_finish_install and booted_mode == "finish_install":
            return response.redirect("/install/finish")
        if progress < 2 or not db_verified:
            return response.redirect("/install/step2")
        response.set_session("install_progress", 3)
        from core.utils import get_restart_instructions
        lang = request.get_session("lang") or getattr(request.app.config, "LANG", "fr")
        context = get_restart_instructions(request.app, target_mode="finish_install", lang=lang)
        page = Page("melodi installation - étape 3", layout_comp().add(install_step_3_page_comp(**context)))
        return await response.render_page(page)

    @staticmethod
    async def install_step4(request: Request, response: Response):
        return response.redirect("/install/step3")

    @staticmethod
    async def install_finish(request: Request, response: Response):
        is_installed = request.app.config.is_installed() and getattr(request.app, "app_is_installed", True)
        is_finish_install = request.app.config.is_finish_install()
        booted_mode = getattr(request.app, "booted_mode", "installer")

        if is_installed and booted_mode != "normal":
            return await response.render_page(AuthWebController._render_restart_required(request, "normal"))
        if is_installed:
            return response.redirect("/")
        if is_finish_install and booted_mode != "finish_install":
            return await response.render_page(AuthWebController._render_restart_required(request, "finish_install"))
        context = {
            "prefix_table": getattr(request.app.config, "PREFIX_TABLE", "ml_"),
            "db_host": getattr(request.app.config, "DB_HOST", "localhost"),
            "db_name": getattr(request.app.config, "DB_NAME", "melodi"),
            "config": request.app.config
        }
        page = Page("melodi installation - finalisation", layout_comp().add(install_finish_page_comp(context=context)))
        return await response.render_page(page)
