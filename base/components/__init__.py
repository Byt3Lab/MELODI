from core.page_builder import Component
from ..config import MODULE_NAME

header_comp = lambda: Component(module_name=MODULE_NAME, name="components.header")
footer_comp = lambda: Component(module_name=MODULE_NAME, name="components.footer")
layout_comp = lambda: Component(module_name=MODULE_NAME, name="components.layout")

home_page_comp = lambda: Component(module_name=MODULE_NAME, name="home")
home_welcome_page_comp = lambda: Component(module_name=MODULE_NAME, name="home_welcome")
login_page_comp = lambda: Component(module_name=MODULE_NAME, name="login")
register_page_comp = lambda: Component(module_name=MODULE_NAME, name="register")

install_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.install")
install_step_1_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step1")
install_step_2_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step2")
install_step_3_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step3")
install_step_4_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.step4")
install_finish_page_comp = lambda: Component(module_name=MODULE_NAME, name="install.finish")
