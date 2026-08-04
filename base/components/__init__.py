from core.page_builder import Component
from ..config import MODULE_NAME

header_comp = lambda: Component(module_name=MODULE_NAME, name="components.header")
footer_comp = lambda: Component(module_name=MODULE_NAME, name="components.footer")
layout_comp = lambda: Component(module_name=MODULE_NAME, name="components.layout")

# Admin-specific layouts
layout_admin_comp = lambda: Component(module_name=MODULE_NAME, name="components.layout_admin")
layout_admin_sidebar_comp = lambda: Component(module_name=MODULE_NAME, name="components.layout_admin_sidebar")
layout_admin_header_comp = lambda: Component(module_name=MODULE_NAME, name="components.layout_admin_header")
layout_admin_scripts_comp = lambda: Component(module_name=MODULE_NAME, name="components.layout_admin_scripts")

# Reusable Filters & Paginations
branch_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.branch_filter", context=context)
geo_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.geo_filter", context=context)
media_picker_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.media_picker", context=context)
user_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.user_filter", context=context)
contact_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.contact_filter", context=context)
role_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.role_filter", context=context)
permission_filter_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.filters.permission_filter", context=context)
pagination_comp = lambda context=None: Component(module_name=MODULE_NAME, name="components.paginations.pagination", context=context)

home_page_comp = lambda: Component(module_name=MODULE_NAME, name="home")
home_welcome_page_comp = lambda: Component(module_name=MODULE_NAME, name="home_welcome")
home_welcome_comp = home_welcome_page_comp  # alias for compatibility
error_database_connexion_page_comp = lambda: Component(module_name=MODULE_NAME, name="error_con_database")
finish_install_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.finish")

login_page_comp = lambda: Component(module_name=MODULE_NAME, name="login")
register_page_comp = lambda: Component(module_name=MODULE_NAME, name="register")
forget_password_page_comp = lambda: Component(module_name=MODULE_NAME, name="forget_password")
reset_password_page_comp = lambda: Component(module_name=MODULE_NAME, name="reset_password")

install_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.install")
install_step_1_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step1")
install_step_2_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step2")
install_step_3_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step3")
install_step_4_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step4")
install_finish_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.finish")


def admin_layout(content_comp: Component) -> Component:
    """
    Constructs the admin dashboard layout hierarchy.
    """
    root = layout_comp()
    admin = layout_admin_comp()
    admin.add(layout_admin_sidebar_comp(), "sidebar")
    admin.add(layout_admin_header_comp(), "header")
    admin.add(layout_admin_scripts_comp(), "scripts")
    admin.add(content_comp, "admin_content")
    root.add(admin)
    return root


def render_branch_filter(
    selected_branch: str = None,
    selected_branches: list = None,
    branches: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "branch_id",
    label: str = "Agences",
    show_label: bool = True,
    auto_submit: bool = True,
    style_type: str = "select",
    mode: str = "submit",
    fetch_url: str = "",
    api_url: str = "/api/base/branches",
    session_url: str = "/api/base/session/branch",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre d'agence autonome API-First."""
    return branch_filter_comp({
        "selected_branch": selected_branch,
        "selected_branches": selected_branches or [],
        "branches": branches or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "auto_submit": auto_submit,
        "style_type": style_type,
        "mode": mode,
        "fetch_url": fetch_url,
        "api_url": api_url,
        "session_url": session_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_geo_filter(
    selected_country: str = None,
    selected_region: str = None,
    selected_city: str = None,
    countries: list = None,
    regions: list = None,
    cities: list = None,
    scope: str = "location",
    is_multi: bool = False,
    max_selection: int = 0,
    filter_id: str = None,
    auto_submit: bool = True,
    style_type: str = "block",
    mode: str = "submit",
    fetch_url: str = "",
    title: str = "Filtre Géographique (Pays, Région, Ville)",
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre géographique autonome API-First (Pays, Région, Ville)."""
    return geo_filter_comp({
        "selected_country": selected_country,
        "selected_region": selected_region,
        "selected_city": selected_city,
        "countries": countries or [],
        "regions": regions or [],
        "cities": cities or [],
        "scope": scope,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "filter_id": filter_id,
        "auto_submit": auto_submit,
        "style_type": style_type,
        "mode": mode,
        "fetch_url": fetch_url,
        "title": title,
        "css_class": css_class,
    })


def render_media_picker(
    selected_media_id: str = None,
    selected_media_ids: list = None,
    param_name: str = "media_id",
    label: str = "Média",
    show_label: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    media_type_filter: str = "",
    mode: str = "input",
    api_url: str = "/api/base/media",
    picker_id: str = None,
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant de sélection de médias autonome API-First."""
    final_id = filter_id or picker_id
    return media_picker_comp({
        "selected_media_id": selected_media_id,
        "selected_media_ids": selected_media_ids or [],
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "media_type_filter": media_type_filter,
        "mode": mode,
        "api_url": api_url,
        "picker_id": final_id,
        "css_class": css_class,
    })


def render_pagination(
    current_page: int = 1,
    total_pages: int = 1,
    total_items: int = None,
    per_page: int = 20,
    query_params: dict = None,
    show_info: bool = True,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant de pagination universel."""
    return pagination_comp({
        "current_page": current_page,
        "total_pages": total_pages,
        "total_items": total_items,
        "per_page": per_page,
        "query_params": query_params or {},
        "show_info": show_info,
        "css_class": css_class,
    })


def render_user_filter(
    selected_user: str = None,
    selected_users: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "user_id",
    label: str = "Utilisateurs",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/base/users",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre utilisateur autonome API-First."""
    return user_filter_comp({
        "selected_user": selected_user,
        "selected_users": selected_users or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_contact_filter(
    selected_contact: str = None,
    selected_contacts: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "contact_id",
    label: str = "Contacts",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/base/contacts",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre contact autonome API-First."""
    return contact_filter_comp({
        "selected_contact": selected_contact,
        "selected_contacts": selected_contacts or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_role_filter(
    selected_role: str = None,
    selected_roles: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "role_id",
    label: str = "Rôles",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/base/roles",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre rôle autonome API-First."""
    return role_filter_comp({
        "selected_role": selected_role,
        "selected_roles": selected_roles or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })


def render_permission_filter(
    selected_permission: str = None,
    selected_permissions: list = None,
    allow_all: bool = True,
    is_multi: bool = False,
    max_selection: int = 0,
    param_name: str = "permission_id",
    label: str = "Permissions",
    show_label: bool = True,
    style_type: str = "modal",
    mode: str = "submit",
    api_url: str = "/api/base/permissions",
    filter_id: str = None,
    css_class: str = "",
) -> Component:
    """Helper pour instancier le composant filtre permission autonome API-First."""
    return permission_filter_comp({
        "selected_permission": selected_permission,
        "selected_permissions": selected_permissions or [],
        "allow_all": allow_all,
        "is_multi": is_multi,
        "max_selection": max_selection,
        "param_name": param_name,
        "label": label,
        "show_label": show_label,
        "style_type": style_type,
        "mode": mode,
        "api_url": api_url,
        "filter_id": filter_id,
        "css_class": css_class,
    })
