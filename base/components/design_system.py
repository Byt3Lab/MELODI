from __future__ import annotations
from functools import lru_cache
from typing import Any
from core.page_builder import Component

MODULE_NAME = "base"


import os
from core import PATH_DIR_BASE_MODULE
from core.utils import join_paths, path_exist

STATIC_COMPONENTS_DIR = join_paths(PATH_DIR_BASE_MODULE, "static", "design_system", "components")


@lru_cache(maxsize=256)
def _has_static_component_asset(target_name: str, ext: str) -> bool:
    """Cache disk existence check in RAM so repeated ds_* calls do zero disk I/O."""
    asset_file = join_paths(STATIC_COMPONENTS_DIR, target_name, f"{target_name}.{ext}")
    return path_exist(asset_file)


def _with_design_system_assets(comp: Component, comp_name: str | None = None) -> Component:
    """
    Ensure core tokens, common modular framework, and dedicated component stylesheets/scripts
    are automatically attached to the component.
    """
    # 1. Assets communs de base (dédupliqués automatiquement avec ordre de priorité garanti)
    comp.require_css([
        "/static/base/design_system/tokens.css",
        "/static/base/design_system/common.css",
        "/static/base/design_system/components.css"
    ], priority=5)
    comp.require_js("/static/base/design_system/common.js", priority=5)

    # 2. Détermination du nom du composant (ex: 'button', 'modal', etc.)
    target_name = comp_name
    if not target_name and comp.name.startswith("design_system.components."):
        raw_name = comp.name.split(".")[-1]
        aliases = {
            "dropdown_menu": "dropdown",
            "accordion": "collapse",
        }
        target_name = aliases.get(raw_name, raw_name)
    elif not target_name:
        target_name = comp.name

    if comp.name.startswith("design_system.components."):
        comp.name = f"ds_{target_name}"

    # 3. Attacher le template correspondant si non encore attaché
    if not comp.templates and target_name:
        comp.add_template(f"design_system/components/{target_name}.html")

    # 4. Chargement automatique des fichiers dédiés CSS et JS s'ils existent (via cache RAM)
    if target_name:
        if _has_static_component_asset(target_name, "css"):
            comp.require_css(f"/static/base/design_system/components/{target_name}/{target_name}.css", priority=20)

        if _has_static_component_asset(target_name, "js"):
            comp.require_js(f"/static/base/design_system/components/{target_name}/{target_name}.js", priority=20)

    return comp


def ds_button(
    label: str = "Bouton",
    variant: str = "primary",
    size: str = "md",
    icon: str | None = None,
    href: str | None = None,
    type: str = "button",
    disabled: bool = False,
    css_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """Factory helper for universal Button component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.button",
        context={
            "label": label,
            "variant": variant,
            "size": size,
            "icon": icon,
            "href": href,
            "type": type,
            "disabled": disabled,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_badge(
    label: str,
    variant: str = "neutral",
    pill: bool = False,
    dot: bool = False,
    css_class: str = "",
) -> Component:
    """Factory helper for universal Badge component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.badge",
        context={
            "label": label,
            "variant": variant,
            "pill": pill,
            "dot": dot,
            "css_class": css_class,
        }
    ))


def ds_card(
    title: str | None = None,
    subtitle: str | None = None,
    has_header_actions: bool = False,
    has_footer: bool = False,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
    actions: list[Component] | Component | None = None,
    footer: list[Component] | Component | None = None,
) -> Component:
    """Factory helper for structural Card component with slots."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.card",
        context={
            "title": title,
            "subtitle": subtitle,
            "has_header_actions": has_header_actions or bool(actions),
            "has_footer": has_footer or bool(footer),
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        },
        children=children,
        slots={"actions": actions, "footer": footer}
    ))


def ds_stat_card(
    label: str = "",
    value: Any = "",
    change: str | None = None,
    is_positive: bool = True,
    change_period: str | None = None,
    icon: str | None = None,
    variant: str = "primary",
    css_class: str = "",
    extra_attrs: str = "",
    *,
    title: str | None = None,
    subtitle: str | None = None,
    color: str | None = None,
    trend: str | None = None,
    trend_value: str | None = None,
) -> Component:
    """Factory helper for KPI StatCard component."""
    final_label = label or title or ""
    final_variant = color or variant
    final_change = change or trend_value
    final_period = change_period or subtitle
    final_positive = is_positive if trend is None else (trend != "down")
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.stat_card",
        context={
            "label": final_label,
            "title": final_label,
            "value": str(value),
            "change": final_change,
            "is_positive": final_positive,
            "change_period": final_period,
            "subtitle": final_period,
            "icon": icon,
            "variant": final_variant,
            "color": final_variant,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_empty_state(
    title: str = "Aucune donnée disponible",
    description: str = "Il n'y a actuellement aucun élément à afficher.",
    icon: str = "inbox",
    action_label: str | None = None,
    action_url: str | None = None,
    action_icon: str | None = None,
    action_attrs: str = "",
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
    *,
    subtitle: str | None = None,
    **kwargs,
) -> Component:
    """Factory helper for EmptyState component."""
    final_desc = subtitle if (subtitle is not None and description == "Il n'y a actuellement aucun élément à afficher.") else description
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.empty_state",
        context={
            "title": title,
            "description": final_desc,
            "icon": icon,
            "action_label": action_label,
            "action_url": action_url,
            "action_icon": action_icon,
            "action_attrs": action_attrs,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        },
        children=children,
    ))


def ds_data_table(
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    empty_message: str = "Aucune donnée enregistrée.",
    css_class: str = "",
    mobile_cards: bool = False,
) -> Component:
    """
    Factory helper for DataTable component.
    columns: [{"key": "id", "label": "#", "align": "left"}, ...]
    rows: [{"id": 1, ...}, ...]
    """
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.data_table",
        context={
            "columns": columns,
            "rows": rows,
            "empty_message": empty_message,
            "css_class": css_class,
            "mobile_cards": mobile_cards,
        }
    ))


def ds_alert(
    message: str,
    title: str | None = None,
    variant: str = "info",
    icon: str | None = None,
    dismissible: bool = True,
    close_attrs: str = "",
    css_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """Factory helper for contextual Alert component."""
    default_icons = {
        "info": "info",
        "success": "check_circle",
        "warning": "warning",
        "danger": "error",
        "primary": "info"
    }
    resolved_icon = icon or default_icons.get(variant, "info")

    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.alert",
        context={
            "message": message,
            "title": title,
            "variant": variant,
            "icon": resolved_icon,
            "dismissible": dismissible,
            "close_attrs": close_attrs,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_modal(
    modal_id: str = "dsModal",
    title: str = "Fenêtre",
    size: str = "md",
    icon: str | None = None,
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
    footer: list[Component] | Component | None = None,
) -> Component:
    """Factory helper for Modal dialog component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.modal",
        context={
            "modal_id": modal_id,
            "title": title,
            "size": size,
            "icon": icon,
            "extra_attrs": extra_attrs,
        },
        children=children,
        slots={"footer": footer}
    ))


def ds_form_field(
    name: str,
    label: str | None = None,
    type: str = "text",
    value: Any = None,
    placeholder: str = "",
    options: list[dict | str] | None = None,
    required: bool = False,
    disabled: bool = False,
    readonly: bool = False,
    hint: str | None = None,
    error: str | None = None,
    icon: str | None = None,
    id: str | None = None,
    css_class: str = "",
    input_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """Factory helper for FormField component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.form_field",
        context={
            "name": name,
            "label": label,
            "type": type,
            "value": value,
            "placeholder": placeholder,
            "options": options or [],
            "required": required,
            "disabled": disabled,
            "readonly": readonly,
            "hint": hint,
            "error": error,
            "icon": icon,
            "id": id or name,
            "css_class": css_class,
            "input_class": input_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_avatar(
    label: str = "",
    image_url: str | None = None,
    initials: str | None = None,
    size: str = "md",
    css_class: str = "",
) -> Component:
    """Factory helper for Avatar component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.avatar",
        context={
            "label": label,
            "image_url": image_url,
            "initials": initials,
            "size": size,
            "css_class": css_class,
        }
    ))


def ds_spinner(label: str | None = None, css_class: str = "") -> Component:
    """Factory helper for Spinner loading component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.spinner",
        context={"label": label, "css_class": css_class}
    ))


def ds_divider(css_class: str = "") -> Component:
    """Factory helper for Divider component."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.divider",
        context={"css_class": css_class}
    ))


def ds_breadcrumb(items: list[dict[str, str]], css_class: str = "mb-3") -> Component:
    """
    Factory helper for Breadcrumb component.
    items: [{"label": "Accueil", "url": "/admin"}, {"label": "Paramètres", "url": ""}]
    """
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.breadcrumb",
        context={"items": items, "css_class": css_class}
    ))


# ── Category 1: Layout & Structure ───────────────────────────────────────────
def ds_container(
    fluid: bool = False,
    max_width: str | None = None,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.container",
        context={"fluid": fluid, "max_width": max_width, "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_row(
    gap: int | None = None,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
    *,
    gutter: int | None = None,
) -> Component:
    final_gap = gap if gap is not None else gutter
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.row",
        context={"gap": final_gap, "gutter": final_gap, "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_column(
    span: int = 12,
    sm: int | None = None,
    md: int | None = None,
    lg: int | None = None,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.column",
        context={"span": span, "sm": sm, "md": md, "lg": lg, "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_grid(
    cols: int = 3,
    gap: int = 4,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.grid",
        context={"cols": cols, "gap": gap, "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_stack(
    direction: str = "vertical",
    gap: int = 3,
    align: str = "stretch",
    justify: str = "start",
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.stack",
        context={"direction": direction, "gap": gap, "align": align, "justify": justify, "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_spacer(size: int = 4, axis: str = "y", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.spacer",
        context={"size": size, "axis": axis, "css_class": css_class}
    ))

def ds_section(
    title: str | None = None,
    subtitle: str | None = None,
    has_actions: bool = False,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
    actions: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.section",
        context={"title": title, "subtitle": subtitle, "has_actions": has_actions or bool(actions), "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
        slots={"actions": actions},
    ))

def ds_page_header(
    title: str,
    subtitle: str | None = None,
    icon: str | None = None,
    css_class: str = "",
    extra_attrs: str = "",
    actions: list[Component] | Component | None = None,
    breadcrumb: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.page_header",
        context={"title": title, "subtitle": subtitle, "icon": icon, "css_class": css_class, "extra_attrs": extra_attrs},
        slots={"actions": actions, "breadcrumb": breadcrumb},
    ))

def ds_page_content(
    fluid: bool = False,
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.page_content",
        context={"fluid": fluid, "css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_page_footer(year: str = "2026", company: str = "MELODI ERP", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.page_footer",
        context={"year": year, "company": company, "css_class": css_class}
    ))

def ds_tabs(tabs: list[dict[str, Any]] | None = None, active_tab: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.tabs",
        context={"tabs": tabs or [], "active_tab": active_tab, "css_class": css_class}
    ))

def ds_accordion(items: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.accordion",
        context={"items": items or [], "css_class": css_class}
    ), comp_name="collapse")

def ds_collapse(items: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    """Factory helper for Bootstrap-style Collapse component."""
    return ds_accordion(items=items, css_class=css_class)


# ── Category 2: Navigation ────────────────────────────────────────────────────
def ds_dropdown_menu(label: str = "Menu", items: list[dict[str, Any]] | None = None, align: str = "left", trigger_variant: str = "secondary", icon: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.dropdown_menu",
        context={"label": label, "items": items or [], "align": align, "trigger_variant": trigger_variant, "icon": icon, "css_class": css_class}
    ))

def ds_user_menu(user_name: str = "Utilisateur", user_email: str = "", user_role: str | None = None, avatar_url: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.user_menu",
        context={"user_name": user_name, "user_email": user_email, "user_role": user_role, "avatar_url": avatar_url, "css_class": css_class}
    ))

def ds_notification_center(unread_count: int = 0, notifications: list[dict[str, Any]] | None = None, view_all_url: str = "/admin/notifications", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.notification_center",
        context={"unread_count": unread_count, "notifications": notifications or [], "view_all_url": view_all_url, "css_class": css_class}
    ))

def ds_search_bar(action: str = "", method: str = "GET", placeholder: str = "Rechercher dans MELODI...", value: str = "", shortcut: str = "⌘K", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.search_bar",
        context={"action": action, "method": method, "placeholder": placeholder, "value": value, "shortcut": shortcut, "css_class": css_class}
    ))

def ds_command_palette(commands: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.command_palette",
        context={"commands": commands or [], "css_class": css_class}
    ))

def ds_back_button(label: str = "Retour", href: str = "javascript:history.back()", css_class: str = "", extra_attrs: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.back_button",
        context={"label": label, "href": href, "css_class": css_class, "extra_attrs": extra_attrs}
    ))

def ds_pagination(current_page: int = 1, total_pages: int = 1, base_url: str = "?", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.pagination",
        context={"current_page": current_page, "total_pages": total_pages, "base_url": base_url, "css_class": css_class}
    ))

def ds_sidebar(
    id: str = "admin-sidebar",
    items: list[dict[str, Any]] | None = None,
    org_name: str = "MELODI ERP",
    org_logo_path: str = "/static/base/icon.png",
    user: dict[str, Any] | None = None,
    is_mobile: bool = False,
    css_class: str = "",
    extra_attrs: str = ""
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.sidebar",
        context={
            "id": id,
            "items": items,
            "org_name": org_name,
            "org_logo_path": org_logo_path,
            "user": user,
            "is_mobile": is_mobile,
            "css_class": css_class,
            "extra_attrs": extra_attrs
        }
    ))


# ── Category 3: Actions ───────────────────────────────────────────────────────
def ds_icon_button(icon: str, variant: str = "secondary", size: str = "md", title: str | None = None, type: str = "button", disabled: bool = False, css_class: str = "", extra_attrs: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.icon_button",
        context={"icon": icon, "variant": variant, "size": size, "title": title, "type": type, "disabled": disabled, "css_class": css_class, "extra_attrs": extra_attrs}
    ))

def ds_button_group(css_class: str = "", extra_attrs: str = "", children: list[Component] | Component | None = None) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.button_group",
        context={"css_class": css_class, "extra_attrs": extra_attrs},
        children=children,
    ))

def ds_link(label: str, href: str = "#", variant: str | None = None, icon: str | None = None, underline: bool = False, target: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.link",
        context={"label": label, "href": href, "variant": variant, "icon": icon, "underline": underline, "target": target, "css_class": css_class}
    ))

def ds_action_menu(actions: list[dict[str, Any]] | None = None, align: str = "right", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.action_menu",
        context={"actions": actions or [], "align": align, "css_class": css_class}
    ))

def ds_split_button(label: str, variant: str = "primary", icon: str | None = None, onclick: str = "", items: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.split_button",
        context={"label": label, "variant": variant, "icon": icon, "onclick": onclick, "items": items or [], "css_class": css_class}
    ))

def ds_toggle_button(label: str, active: bool = False, icon: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.toggle_button",
        context={"label": label, "active": active, "icon": icon, "css_class": css_class}
    ))

def ds_copy_button(text: str, label: str = "Copier", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.copy_button",
        context={"text": text, "label": label, "css_class": css_class}
    ))

def ds_refresh_button(label: str | None = None, onclick: str = "", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.refresh_button",
        context={"label": label, "onclick": onclick, "css_class": css_class}
    ))

def ds_submit_button(label: str = "Enregistrer", variant: str = "primary", size: str = "md", icon: str | None = None, disabled: bool = False, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.submit_button",
        context={"label": label, "variant": variant, "size": size, "icon": icon, "disabled": disabled, "css_class": css_class}
    ))


# ── Category 4: Formulaires ───────────────────────────────────────────────────
def ds_form(action: str = "", method: str = "POST", enctype: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.form",
        context={"action": action, "method": method, "enctype": enctype, "css_class": css_class}
    ))

def ds_form_actions(align: str = "end", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.form_actions",
        context={"align": align, "css_class": css_class}
    ))

def ds_switch(name: str, label: str | None = None, checked: bool = False, disabled: bool = False, onchange: str = "", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.switch",
        context={"name": name, "label": label, "checked": checked, "disabled": disabled, "onchange": onchange, "css_class": css_class}
    ))

def ds_checkbox(name: str, label: str, value: str = "1", description: str | None = None, checked: bool = False, disabled: bool = False, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.checkbox",
        context={"name": name, "label": label, "value": value, "description": description, "checked": checked, "disabled": disabled, "css_class": css_class}
    ))

def ds_radio_group(name: str, options: list[dict[str, Any]], group_label: str | None = None, selected: Any = None, inline: bool = False, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.radio_group",
        context={"name": name, "options": options, "group_label": group_label, "selected": selected, "inline": inline, "css_class": css_class}
    ))

def ds_select(name: str, options: list[Any], label: str | None = None, selected: Any = None, placeholder: str | None = None, required: bool = False, disabled: bool = False, error: str | None = None, help_text: str | None = None, onchange: str = "", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.select",
        context={"name": name, "options": options, "label": label, "selected": selected, "placeholder": placeholder, "required": required, "disabled": disabled, "error": error, "help_text": help_text, "onchange": onchange, "css_class": css_class}
    ))

def ds_date_picker(name: str, label: str | None = None, value: str = "", min: str | None = None, max: str | None = None, required: bool = False, disabled: bool = False, help_text: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.date_picker",
        context={"name": name, "label": label, "value": value, "min": min, "max": max, "required": required, "disabled": disabled, "help_text": help_text, "css_class": css_class}
    ))

def ds_file_input(name: str = "file", label: str | None = None, accept: str | None = None, multiple: bool = False, hint: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.file_input",
        context={"name": name, "label": label, "accept": accept, "multiple": multiple, "hint": hint, "css_class": css_class}
    ))

def ds_tag_input(tags: list[str] | None = None, label: str | None = None, placeholder: str = "Ajouter un tag...", help_text: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.tag_input",
        context={"tags": tags or [], "label": label, "placeholder": placeholder, "help_text": help_text, "css_class": css_class}
    ))


# ── Category 5: Données et Tableaux ───────────────────────────────────────────
def ds_table(headers: list[Any] | None = None, striped: bool = False, hover: bool = True, borderless: bool = False, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.table",
        context={"headers": headers or [], "striped": striped, "hover": hover, "borderless": borderless, "css_class": css_class}
    ))

def ds_description_list(items: list[Any] | None = None, horizontal: bool = True, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.description_list",
        context={"items": items or [], "horizontal": horizontal, "css_class": css_class}
    ))

def ds_progress_bar(value: int = 0, label: str | None = None, variant: str = "primary", show_percentage: bool = True, animated: bool = False, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.progress_bar",
        context={"value": value, "label": label, "variant": variant, "show_percentage": show_percentage, "animated": animated, "css_class": css_class}
    ))

def ds_status_badge(status: str, label: str | None = None, pill: bool = True, dot: bool = True, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.status_badge",
        context={"status": status, "label": label or status, "pill": pill, "dot": dot, "css_class": css_class}
    ))

def ds_timeline(items: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.timeline",
        context={"items": items or [], "css_class": css_class}
    ))

def ds_tree_view(nodes: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.tree_view",
        context={"nodes": nodes or [], "css_class": css_class}
    ))


# ── Category 6: Dialogues et Notifications ────────────────────────────────────
def ds_drawer(id: str = "ds-drawer", title: str = "Détails", subtitle: str | None = None, position: str = "right", width: str = "420px", has_footer: bool = False, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.drawer",
        context={"id": id, "title": title, "subtitle": subtitle, "position": position, "width": width, "has_footer": has_footer, "css_class": css_class}
    ))

def ds_toast(title: str | None = None, message: str = "", variant: str = "info", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.toast",
        context={"title": title, "message": message, "variant": variant, "css_class": css_class}
    ))

def ds_tooltip(text: str, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.tooltip",
        context={"text": text, "css_class": css_class}
    ))

def ds_skeleton(
    shape: str = "rect",
    preset: str | None = None,
    width: str = "100%",
    height: str = "1rem",
    rows: int = 5,
    cols: int = 4,
    items: int = 4,
    fields: int = 3,
    with_image: bool = False,
    css_class: str = ""
) -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.skeleton",
        context={
            "shape": shape,
            "preset": preset,
            "width": width,
            "height": height,
            "rows": rows,
            "cols": cols,
            "items": items,
            "fields": fields,
            "with_image": with_image,
            "css_class": css_class
        }
    ))

def ds_error_state(title: str = "Une erreur est survenue", message: str | None = None, retry_url: str | None = None, back_url: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.error_state",
        context={"title": title, "message": message, "retry_url": retry_url, "back_url": back_url, "css_class": css_class}
    ))

def ds_success_state(title: str = "Opération réussie !", message: str | None = None, action_url: str | None = None, action_label: str = "Continuer", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.success_state",
        context={"title": title, "message": message, "action_url": action_url, "action_label": action_label, "css_class": css_class}
    ))

def ds_offline_indicator(message: str = "Connexion perdue. Tentative de reconnexion en cours...", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.offline_indicator",
        context={"message": message, "css_class": css_class}
    ))

def ds_confirm_dialog(id: str = "ds-confirm-modal", title: str = "Confirmer l'opération", message: str = "", confirm_url: str = "", confirm_label: str = "Confirmer", cancel_label: str = "Annuler", method: str = "POST", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.confirm_dialog",
        context={"id": id, "title": title, "message": message, "confirm_url": confirm_url, "confirm_label": confirm_label, "cancel_label": cancel_label, "method": method, "css_class": css_class}
    ))


# ── Category 7: Fichiers et Médias ───────────────────────────────────────────
def ds_file_preview(name: str, size: str = "", url: str | None = None, is_image: bool = False, delete_url: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.file_preview",
        context={"name": name, "size": size, "url": url, "is_image": is_image, "delete_url": delete_url, "css_class": css_class}
    ))

def ds_attachment_list(files: list[dict[str, Any]] | None = None, title: str | None = "Pièces jointes", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.attachment_list",
        context={"files": files or [], "title": title, "css_class": css_class}
    ))

def ds_image_gallery(images: list[Any] | None = None, cols: int = 4, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.image_gallery",
        context={"images": images or [], "cols": cols, "css_class": css_class}
    ))

def ds_download_link(label: str = "Télécharger", url: str = "#", size: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.download_link",
        context={"label": label, "url": url, "size": size, "css_class": css_class}
    ))


# ── Category 8: Gestion métier ERP ───────────────────────────────────────────
def ds_record_header(title: str, record_id: str | int = "", status: str | None = None, status_variant: str = "neutral", subtitle: str | None = None, icon: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.record_header",
        context={"title": title, "record_id": record_id, "status": status, "status_variant": status_variant, "subtitle": subtitle, "icon": icon, "css_class": css_class}
    ))

def ds_record_details(fields: list[dict[str, Any]] | None = None, title: str | None = "Informations générales", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.record_details",
        context={"fields": fields or [], "title": title, "css_class": css_class}
    ))

def ds_record_actions(edit_url: str | None = None, print_url: str | None = None, export_url: str | None = None, delete_url: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.record_actions",
        context={"edit_url": edit_url, "print_url": print_url, "export_url": export_url, "delete_url": delete_url, "css_class": css_class}
    ))

def ds_activity_feed(activities: list[dict[str, Any]] | None = None, title: str | None = "Historique d'activité", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.activity_feed",
        context={"activities": activities or [], "title": title, "css_class": css_class}
    ))

def ds_approval_status(steps: list[dict[str, Any]] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.approval_status",
        context={"steps": steps or [], "css_class": css_class}
    ))

def ds_audit_log(logs: list[dict[str, Any]] | None = None, title: str = "Journal d'audit", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.audit_log",
        context={"logs": logs or [], "title": title, "css_class": css_class}
    ))


# ── Category 9: Tableaux de bord et Graphiques ────────────────────────────────
def ds_chart(id: str = "ds-chart-canvas", type: str = "line", title: str | None = None, subtitle: str | None = None, height: str = "280px", data: dict[str, Any] | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.chart",
        context={"id": id, "type": type, "title": title, "subtitle": subtitle, "height": height, "data": data or {}, "css_class": css_class}
    ))

def ds_dashboard_grid(cols: int = 12, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.dashboard_grid",
        context={"cols": cols, "css_class": css_class}
    ))

def ds_dashboard_widget(title: str, span: int = 6, icon: str | None = None, refreshable: bool = True, on_refresh: str = "", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.dashboard_widget",
        context={"title": title, "span": span, "icon": icon, "refreshable": refreshable, "on_refresh": on_refresh, "css_class": css_class}
    ))

def ds_date_filter(active_range: str = "7d", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.date_filter",
        context={"active_range": active_range, "css_class": css_class}
    ))

def ds_kpi_widget(title: str, value: Any, change: str | None = None, is_positive: bool = True, period: str | None = None, unit: str | None = None, icon: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.kpi_widget",
        context={"title": title, "value": value, "change": change, "is_positive": is_positive, "period": period, "unit": unit, "icon": icon, "css_class": css_class}
    ))


# ── Category 10: Recherche et Filtres ─────────────────────────────────────────
def ds_filter_bar(search_query: str = "", search_placeholder: str = "Rechercher...", search_param: str = "search", method: str = "GET", action: str = "", reset_url: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.filter_bar",
        context={"search_query": search_query, "search_placeholder": search_placeholder, "search_param": search_param, "method": method, "action": action, "reset_url": reset_url, "css_class": css_class}
    ))

def ds_filter_chip(label: str, value: str, remove_url: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.filter_chip",
        context={"label": label, "value": value, "remove_url": remove_url, "css_class": css_class}
    ))

def ds_sort_selector(options: list[dict[str, Any]], selected: str | None = None, name: str = "sort", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.sort_selector",
        context={"options": options, "selected": selected, "name": name, "css_class": css_class}
    ))

def ds_view_switcher(current_view: str = "table", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.view_switcher",
        context={"current_view": current_view, "css_class": css_class}
    ))


# ── Category 11: Permissions et Accès ─────────────────────────────────────────
def ds_permission_gate(is_allowed: bool = True, fallback_message: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.permission_gate",
        context={"is_allowed": is_allowed, "fallback_message": fallback_message, "css_class": css_class}
    ))

def ds_access_denied(title: str = "Accès refusé", message: str | None = None, return_url: str = "/admin", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.access_denied",
        context={"title": title, "message": message, "return_url": return_url, "css_class": css_class}
    ))


# ── Category 12: Éléments visuels fondamentaux ────────────────────────────────
def ds_icon(name: str, size: int = 18, fill: str | None = None, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.icon",
        context={"name": name, "size": size, "fill": fill, "css_class": css_class}
    ))

def ds_heading(text: str, level: int = 1, css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.heading",
        context={"text": text, "level": level, "css_class": css_class}
    ))

def ds_theme_switcher(css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.theme_switcher",
        context={"css_class": css_class}
    ))

def ds_language_switcher(current_lang: str = "FR", css_class: str = "") -> Component:
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.language_switcher",
        context={"current_lang": current_lang, "css_class": css_class}
    ))


# ── Category 13: Composants inspirés de Bootstrap 5 ──────────────────────────
def ds_close_button(aria_label: str = "Fermer", dismiss: str = "", css_class: str = "", extra_attrs: str = "") -> Component:
    """Factory helper for Bootstrap-style Close Button."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.close_button",
        context={"aria_label": aria_label, "dismiss": dismiss, "css_class": css_class, "extra_attrs": extra_attrs}
    ), comp_name="close_button")

def ds_list_group(items: list[dict[str, Any]] | None = None, flush: bool = False, css_class: str = "", extra_attrs: str = "") -> Component:
    """Factory helper for Bootstrap-style List Group."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.list_group",
        context={"items": items or [], "flush": flush, "css_class": css_class, "extra_attrs": extra_attrs}
    ), comp_name="list_group")

def ds_navbar(brand: str = "MELODI", brand_url: str = "/", brand_logo: str = "", css_class: str = "", extra_attrs: str = "") -> Component:
    """Factory helper for Bootstrap-style Navbar."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.navbar",
        context={"brand": brand, "brand_url": brand_url, "brand_logo": brand_logo, "css_class": css_class, "extra_attrs": extra_attrs}
    ), comp_name="navbar")

def ds_carousel(carousel_id: str = "dsCarousel", slides: list[dict[str, Any]] | None = None, interval: int = 5000, css_class: str = "", extra_attrs: str = "") -> Component:
    """Factory helper for Bootstrap-style Carousel."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.carousel",
        context={"carousel_id": carousel_id, "slides": slides or [], "interval": interval, "css_class": css_class, "extra_attrs": extra_attrs}
    ), comp_name="carousel")

def ds_popover(title: str = "", content: str = "", css_class: str = "", extra_attrs: str = "") -> Component:
    """Factory helper for Bootstrap-style Popover."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.popover",
        context={"title": title, "content": content, "css_class": css_class, "extra_attrs": extra_attrs}
    ), comp_name="popover")

def ds_scrollspy(target: str = "#navbar-example", offset: int = 10, css_class: str = "", extra_attrs: str = "") -> Component:
    """Factory helper for Bootstrap-style ScrollSpy."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.scrollspy",
        context={"target": target, "offset": offset, "css_class": css_class, "extra_attrs": extra_attrs}
    ), comp_name="scrollspy")


# ── Category 14: Composants Style Flutter & ERP Avancés ───────────────────────
def ds_list_tile(
    title: str,
    subtitle: str | None = None,
    icon: str | None = None,
    avatar_text: str | None = None,
    badge: str | None = None,
    badge_variant: str = "neutral",
    href: str | None = None,
    clickable: bool = False,
    css_class: str = "",
    extra_attrs: str = "",
    trailing: list[Component] | Component | None = None,
    *,
    leading_icon: str | None = None,
    leading_color: str = "primary",
) -> Component:
    """Flutter-style ListTile with leading icon/avatar, title, subtitle, and trailing slot/badge."""
    final_icon = icon or leading_icon
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.list_tile",
        context={
            "title": title,
            "subtitle": subtitle,
            "icon": final_icon,
            "leading_color": leading_color,
            "avatar_text": avatar_text,
            "badge": badge,
            "badge_variant": badge_variant,
            "href": href,
            "clickable": clickable or bool(href) or ("@click" in extra_attrs),
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        },
        slots={"trailing": trailing},
    ))


def ds_segmented_control(
    items: list[dict[str, Any]],
    active_value: str = "",
    size: str = "sm",
    css_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """
    Flutter/Cupertino-style Segmented Control.
    items: [{"label": "Tous", "value": "", "icon": "apps", "count": 12, "attrs": '@click="..."', "active_expr": "..."}]
    """
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.segmented_control",
        context={
            "items": items or [],
            "active_value": active_value,
            "size": size,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_info_tile(
    label: str,
    value: Any = "",
    icon: str = "info",
    variant: str = "primary",
    href: str | None = None,
    empty_text: str = "—",
    copyable: bool = False,
    css_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """Key/Value metadata tile with icon medallion for 360° record detail views."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.info_tile",
        context={
            "label": label,
            "value": value,
            "icon": icon,
            "variant": variant,
            "href": href,
            "empty_text": empty_text,
            "copyable": copyable,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_sticky_action_bar(
    message: str = "",
    icon: str = "info",
    css_class: str = "",
    extra_attrs: str = "",
    actions: list[Component] | Component | None = None,
    *,
    status_text: str = "",
) -> Component:
    """Floating bottom action bar with glassmorphic blur for forms and bulk selections."""
    final_msg = message or status_text
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.sticky_action_bar",
        context={
            "message": final_msg,
            "icon": icon,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        },
        slots={"actions": actions},
    ))


def ds_stepper(
    steps: list[dict[str, Any]],
    current_step: int = 0,
    css_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """
    ERP workflow / process Stepper bar.
    steps: [{"label": "Brouillon", "subtitle": "Création", "icon": "edit", "status": "completed|active|pending"}]
    """
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.stepper",
        context={
            "steps": steps or [],
            "current_step": current_step,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_kanban_card(
    title: str,
    subtitle: str | None = None,
    avatar_text: str | None = None,
    badge: str | None = None,
    badge_variant: str = "info",
    email: str | None = None,
    phone: str | None = None,
    amount: str | None = None,
    status_color: str = "primary",
    css_class: str = "",
    extra_attrs: str = "",
    children: list[Component] | Component | None = None,
    actions: list[Component] | Component | None = None,
    *,
    badge_text: str | None = None,
    badge_color: str | None = None,
) -> Component:
    """ERP Kanban / Grid Card for displaying records in card view."""
    final_badge = badge or badge_text
    final_badge_variant = badge_color or badge_variant
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.kanban_card",
        context={
            "title": title,
            "subtitle": subtitle,
            "avatar_text": avatar_text,
            "badge": final_badge,
            "badge_variant": final_badge_variant,
            "email": email,
            "phone": phone,
            "amount": amount,
            "status_color": status_color,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        },
        children=children,
        slots={"actions": actions},
    ))


def ds_status_ribbon(
    label: str = "",
    variant: str = "success",
    position: str = "top-right",
    css_class: str = "",
    extra_attrs: str = "",
    *,
    text: str = "",
    color: str | None = None,
) -> Component:
    """Corner or top status ribbon badge for record cards."""
    final_label = label or text
    final_variant = color or variant
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.status_ribbon",
        context={
            "label": final_label,
            "variant": final_variant,
            "position": position,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_quick_action_card(
    title: str,
    description: str = "",
    icon: str = "bolt",
    variant: str = "primary",
    href: str = "javascript:void(0)",
    css_class: str = "",
    extra_attrs: str = "",
    *,
    color: str | None = None,
) -> Component:
    """Interactive quick action card with icon medallion and hover arrow."""
    final_variant = color or variant
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.quick_action_card",
        context={
            "title": title,
            "description": description,
            "icon": icon,
            "variant": final_variant,
            "href": href,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


def ds_avatar_group(
    avatars: list[dict[str, str]] | None = None,
    max_visible: int = 4,
    size: str = "sm",
    css_class: str = "",
    *,
    items: list[dict[str, str]] | None = None,
) -> Component:
    """Stacked overlapping avatars with +N counter."""
    final_avatars = avatars if avatars is not None else (items or [])
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.avatar_group",
        context={
            "avatars": final_avatars,
            "max_visible": max_visible,
            "size": size,
            "css_class": css_class,
        }
    ))


def ds_callout(
    title: str,
    message: str = "",
    icon: str = "lightbulb",
    variant: str = "info",
    css_class: str = "",
    extra_attrs: str = "",
    actions: list[Component] | Component | None = None,
) -> Component:
    """Pedagogical UX tip / callout banner with left accent border."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.callout",
        context={
            "title": title,
            "message": message,
            "icon": icon,
            "variant": variant,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        },
        slots={"actions": actions},
    ))


def ds_secret_field(
    name: str = "secret_key",
    label: str | None = None,
    value: str = "",
    placeholder: str = "••••••••••••••••",
    readonly: bool = True,
    copyable: bool = True,
    css_class: str = "",
    extra_attrs: str = "",
) -> Component:
    """API Key / Token / Secret field with show/hide toggle and copy button."""
    return _with_design_system_assets(Component(
        module_name=MODULE_NAME,
        name="design_system.components.secret_field",
        context={
            "name": name,
            "label": label,
            "value": value,
            "placeholder": placeholder,
            "readonly": readonly,
            "copyable": copyable,
            "css_class": css_class,
            "extra_attrs": extra_attrs,
        }
    ))


