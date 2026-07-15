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
