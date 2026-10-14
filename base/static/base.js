/**
 * MELODI ERP — Core UI & Interaction Engine (Zero-Bootstrap Native Engine)
 * Fully replaces Bootstrap JS with a lightweight, accessible, high-performance vanilla implementation.
 */
(function () {
    'use strict';

    // Instances cache for modal, collapse, tab, dropdown, offcanvas
    const modalInstances = new WeakMap();
    const collapseInstances = new WeakMap();
    const tabInstances = new WeakMap();
    const dropdownInstances = new WeakMap();
    const offcanvasInstances = new WeakMap();

    function getElement(elementOrSelector) {
        if (!elementOrSelector) return null;
        if (typeof elementOrSelector === 'string') {
            try {
                return document.querySelector(elementOrSelector);
            } catch (e) {
                return document.getElementById(elementOrSelector);
            }
        }
        return elementOrSelector instanceof Element ? elementOrSelector : null;
    }

    function getTargetFromTrigger(triggerEl) {
        if (!triggerEl) return null;
        const selector = triggerEl.getAttribute('data-bs-target') ||
                         triggerEl.getAttribute('data-ds-target') ||
                         triggerEl.getAttribute('data-target') ||
                         triggerEl.getAttribute('href');
        if (!selector || selector === '#') return null;
        return getElement(selector);
    }

    /* ── 1. Native Modal ──────────────────────────────────────────────────────── */
    class Modal {
        constructor(elementOrId, options = {}) {
            this.el = getElement(elementOrId);
            if (!this.el) return;
            this.options = Object.assign({
                backdrop: true,
                keyboard: true
            }, options);

            const dataBackdrop = this.el.getAttribute('data-bs-backdrop') || this.el.getAttribute('data-ds-backdrop');
            if (dataBackdrop === 'static') this.options.backdrop = 'static';
            else if (dataBackdrop === 'false') this.options.backdrop = false;

            const dataKeyboard = this.el.getAttribute('data-bs-keyboard') || this.el.getAttribute('data-ds-keyboard');
            if (dataKeyboard === 'false') this.options.keyboard = false;

            this.isShown = false;
            this.backdropEl = null;
            modalInstances.set(this.el, this);
            this.el._melodi_modal = this;
        }

        static getInstance(el) {
            const dom = getElement(el);
            return dom ? (modalInstances.get(dom) || dom._melodi_modal || null) : null;
        }

        static getOrCreateInstance(el, config = {}) {
            const dom = getElement(el);
            if (!dom) return null;
            let instance = Modal.getInstance(dom);
            if (!instance) {
                instance = new Modal(dom, config);
            }
            return instance;
        }

        show() {
            if (!this.el || this.isShown) return;
            this.el.dispatchEvent(new CustomEvent('show.bs.modal', { bubbles: true }));

            this.isShown = true;
            document.body.classList.add('modal-open');

            // Backdrop
            if (this.options.backdrop !== false) {
                this.backdropEl = document.createElement('div');
                this.backdropEl.className = 'modal-backdrop fade';
                document.body.appendChild(this.backdropEl);
                // Trigger reflow for CSS fade
                void this.backdropEl.offsetWidth;
                this.backdropEl.classList.add('show');
            }

            this.el.style.display = 'block';
            this.el.removeAttribute('aria-hidden');
            this.el.setAttribute('aria-modal', 'true');
            this.el.setAttribute('role', 'dialog');
            void this.el.offsetWidth; // Reflow
            this.el.classList.add('show');

            this.el.dispatchEvent(new CustomEvent('shown.bs.modal', { bubbles: true }));
        }

        hide() {
            if (!this.el || !this.isShown) return;
            this.el.dispatchEvent(new CustomEvent('hide.bs.modal', { bubbles: true }));

            this.isShown = false;
            this.el.classList.remove('show');
            this.el.setAttribute('aria-hidden', 'true');
            this.el.removeAttribute('aria-modal');

            if (this.backdropEl) {
                this.backdropEl.classList.remove('show');
            }

            setTimeout(() => {
                if (!this.isShown) {
                    this.el.style.display = 'none';
                    if (this.backdropEl && this.backdropEl.parentNode) {
                        this.backdropEl.parentNode.removeChild(this.backdropEl);
                        this.backdropEl = null;
                    }
                    // Only remove modal-open if no other open modals exist
                    if (!document.querySelector('.modal.show, .ds-modal.show')) {
                        document.body.classList.remove('modal-open');
                    }
                    this.el.dispatchEvent(new CustomEvent('hidden.bs.modal', { bubbles: true }));
                }
            }, 180);
        }

        toggle() {
            if (this.isShown) {
                this.hide();
            } else {
                this.show();
            }
        }
    }

    /* ── 2. Native Tab ────────────────────────────────────────────────────────── */
    class Tab {
        constructor(elementOrId) {
            this.el = getElement(elementOrId);
            if (!this.el) return;
            tabInstances.set(this.el, this);
            this.el._melodi_tab = this;
        }

        static getInstance(el) {
            const dom = getElement(el);
            return dom ? (tabInstances.get(dom) || dom._melodi_tab || null) : null;
        }

        static getOrCreateInstance(el) {
            const dom = getElement(el);
            if (!dom) return null;
            let instance = Tab.getInstance(dom);
            if (!instance) {
                instance = new Tab(dom);
            }
            return instance;
        }

        show() {
            if (!this.el || this.el.classList.contains('active')) return;
            this.el.dispatchEvent(new CustomEvent('show.bs.tab', { bubbles: true }));

            const targetPane = getTargetFromTrigger(this.el);

            // 1. Deactivate other tabs in same list/nav
            const nav = this.el.closest('.nav, .ds-tabs, ul, [role="tablist"]');
            if (nav) {
                nav.querySelectorAll('.nav-link, .ds-tab-btn, [role="tab"]').forEach(tab => {
                    tab.classList.remove('active');
                    tab.setAttribute('aria-selected', 'false');
                });
            }

            // 2. Activate this tab
            this.el.classList.add('active');
            this.el.setAttribute('aria-selected', 'true');

            // 3. Switch panes
            if (targetPane) {
                const tabContent = targetPane.closest('.tab-content, .ds-tab-content') || targetPane.parentElement;
                if (tabContent) {
                    tabContent.querySelectorAll('.tab-pane, .ds-tab-pane').forEach(pane => {
                        pane.classList.remove('active', 'show');
                    });
                }
                targetPane.classList.add('active');
                void targetPane.offsetWidth;
                targetPane.classList.add('show');
            }

            this.el.dispatchEvent(new CustomEvent('shown.bs.tab', { bubbles: true }));
        }
    }

    /* ── 3. Native Collapse ───────────────────────────────────────────────────── */
    class Collapse {
        constructor(elementOrId, options = {}) {
            this.el = getElement(elementOrId);
            if (!this.el) return;
            this.options = Object.assign({ toggle: true }, options);
            collapseInstances.set(this.el, this);
            this.el._melodi_collapse = this;
        }

        static getInstance(el) {
            const dom = getElement(el);
            return dom ? (collapseInstances.get(dom) || dom._melodi_collapse || null) : null;
        }

        static getOrCreateInstance(el, config = {}) {
            const dom = getElement(el);
            if (!dom) return null;
            let instance = Collapse.getInstance(dom);
            if (!instance) {
                instance = new Collapse(dom, config);
            }
            return instance;
        }

        show() {
            if (!this.el) return;
            this.el.dispatchEvent(new CustomEvent('show.bs.collapse', { bubbles: true }));
            this.el.classList.remove('collapse');
            this.el.classList.add('collapsing');
            this.el.style.height = this.el.scrollHeight + 'px';

            setTimeout(() => {
                this.el.classList.remove('collapsing');
                this.el.classList.add('collapse', 'show');
                this.el.style.height = '';
                this.el.dispatchEvent(new CustomEvent('shown.bs.collapse', { bubbles: true }));
            }, 250);

            // Update triggers aria-expanded
            document.querySelectorAll(`[data-bs-target="#${this.el.id}"], [href="#${this.el.id}"], [data-ds-target="#${this.el.id}"]`).forEach(trig => {
                trig.setAttribute('aria-expanded', 'true');
                trig.classList.remove('collapsed');
            });
        }

        hide() {
            if (!this.el) return;
            this.el.dispatchEvent(new CustomEvent('hide.bs.collapse', { bubbles: true }));
            this.el.style.height = this.el.getBoundingClientRect().height + 'px';
            void this.el.offsetHeight;
            this.el.classList.add('collapsing');
            this.el.classList.remove('collapse', 'show');
            this.el.style.height = '';

            setTimeout(() => {
                this.el.classList.remove('collapsing');
                this.el.classList.add('collapse');
                this.el.dispatchEvent(new CustomEvent('hidden.bs.collapse', { bubbles: true }));
            }, 250);

            document.querySelectorAll(`[data-bs-target="#${this.el.id}"], [href="#${this.el.id}"], [data-ds-target="#${this.el.id}"]`).forEach(trig => {
                trig.setAttribute('aria-expanded', 'false');
                trig.classList.add('collapsed');
            });
        }

        toggle() {
            if (this.el.classList.contains('show')) {
                this.hide();
            } else {
                this.show();
            }
        }
    }

    /* ── 4. Native Alert ──────────────────────────────────────────────────────── */
    class Alert {
        constructor(elementOrId) {
            this.el = getElement(elementOrId);
        }

        close() {
            if (!this.el) return;
            this.el.dispatchEvent(new CustomEvent('close.bs.alert', { bubbles: true }));
            this.el.classList.remove('show');
            this.el.style.opacity = '0';
            this.el.style.transition = 'opacity 0.15s linear';
            setTimeout(() => {
                if (this.el && this.el.parentNode) {
                    this.el.parentNode.removeChild(this.el);
                }
            }, 180);
        }
    }

    /* ── 5. Native Dropdown ───────────────────────────────────────────────────── */
    class Dropdown {
        constructor(elementOrId) {
            this.el = getElement(elementOrId);
        }

        toggle() {
            if (!this.el) return;
            const menu = this.el.nextElementSibling || this.el.parentElement.querySelector('.dropdown-menu, .ds-dropdown-menu');
            if (menu) {
                const isShown = menu.classList.contains('show');
                // Close all other dropdowns
                document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show').forEach(m => m.classList.remove('show'));
                if (!isShown) {
                    menu.classList.add('show');
                }
            }
        }
    }

    /* ── 6. Native Offcanvas / Drawer ─────────────────────────────────────────── */
    class Offcanvas {
        constructor(elementOrId, options = {}) {
            this.el = getElement(elementOrId);
            if (!this.el) return;
            this.options = Object.assign({
                backdrop: true,
                keyboard: true,
                scroll: false
            }, options);

            const dataBackdrop = this.el.getAttribute('data-bs-backdrop') || this.el.getAttribute('data-ds-backdrop');
            if (dataBackdrop === 'false') this.options.backdrop = false;

            this.isShown = false;
            this.backdropEl = null;
            offcanvasInstances.set(this.el, this);
            this.el._melodi_offcanvas = this;
        }

        static getInstance(el) {
            const dom = getElement(el);
            return dom ? (offcanvasInstances.get(dom) || dom._melodi_offcanvas || null) : null;
        }

        static getOrCreateInstance(el, config = {}) {
            const dom = getElement(el);
            if (!dom) return null;
            let instance = Offcanvas.getInstance(dom);
            if (!instance) {
                instance = new Offcanvas(dom, config);
            }
            return instance;
        }

        show() {
            if (!this.el || this.isShown) return;
            this.el.dispatchEvent(new CustomEvent('show.bs.offcanvas', { bubbles: true }));

            this.isShown = true;
            document.body.classList.add('offcanvas-open');

            // Backdrop
            if (this.options.backdrop !== false) {
                this.backdropEl = document.createElement('div');
                this.backdropEl.className = 'offcanvas-backdrop fade';
                document.body.appendChild(this.backdropEl);
                void this.backdropEl.offsetWidth;
                this.backdropEl.classList.add('show');
                this.backdropEl.addEventListener('click', () => this.hide());
            }

            this.el.classList.add('show');
            this.el.removeAttribute('aria-hidden');
            this.el.setAttribute('aria-modal', 'true');
            this.el.setAttribute('role', 'dialog');

            this.el.dispatchEvent(new CustomEvent('shown.bs.offcanvas', { bubbles: true }));
        }

        hide() {
            if (!this.el || !this.isShown) return;
            this.el.dispatchEvent(new CustomEvent('hide.bs.offcanvas', { bubbles: true }));

            this.isShown = false;
            this.el.classList.remove('show');
            this.el.setAttribute('aria-hidden', 'true');
            this.el.removeAttribute('aria-modal');

            if (this.backdropEl) {
                this.backdropEl.classList.remove('show');
                setTimeout(() => {
                    if (this.backdropEl && this.backdropEl.parentNode) {
                        this.backdropEl.parentNode.removeChild(this.backdropEl);
                    }
                    this.backdropEl = null;
                }, 200);
            }

            setTimeout(() => {
                if (!document.querySelector('.offcanvas.show, .ds-offcanvas.show')) {
                    document.body.classList.remove('offcanvas-open');
                }
                this.el.dispatchEvent(new CustomEvent('hidden.bs.offcanvas', { bubbles: true }));
            }, 200);
        }

        toggle() {
            if (this.isShown || this.el.classList.contains('show')) {
                this.hide();
            } else {
                this.show();
            }
        }
    }

    /* ── 7. Global Event Delegation ───────────────────────────────────────────── */
    document.addEventListener('click', (e) => {
        // A. Modal Trigger
        const modalTrigger = e.target.closest('[data-bs-toggle="modal"], [data-ds-modal], [data-toggle="modal"]');
        if (modalTrigger) {
            e.preventDefault();
            const targetModal = getTargetFromTrigger(modalTrigger);
            if (targetModal) {
                const inst = Modal.getOrCreateInstance(targetModal);
                if (inst) inst.show();
            }
            return;
        }

        // B. Modal Dismiss
        const modalDismiss = e.target.closest('[data-bs-dismiss="modal"], [data-ds-dismiss="modal"], [data-dismiss="modal"]');
        if (modalDismiss) {
            e.preventDefault();
            const activeModal = modalDismiss.closest('.modal, .ds-modal');
            if (activeModal) {
                const inst = Modal.getOrCreateInstance(activeModal);
                if (inst) inst.hide();
            }
            return;
        }

        // C. Modal Backdrop click
        const activeModal = e.target.closest('.modal, .ds-modal');
        if (activeModal && e.target === activeModal) {
            const inst = Modal.getOrCreateInstance(activeModal);
            if (inst && inst.options.backdrop !== 'static') {
                inst.hide();
            }
            return;
        }

        // D. Tab Switch
        const tabTrigger = e.target.closest('[data-bs-toggle="tab"], [data-bs-toggle="pill"], [data-ds-tab], [data-toggle="tab"]');
        if (tabTrigger) {
            e.preventDefault();
            const inst = Tab.getOrCreateInstance(tabTrigger);
            if (inst) inst.show();
            return;
        }

        // E. Collapse Trigger
        const collapseTrigger = e.target.closest('[data-bs-toggle="collapse"], [data-ds-collapse], [data-toggle="collapse"]');
        if (collapseTrigger) {
            e.preventDefault();
            const targetCollapse = getTargetFromTrigger(collapseTrigger);
            if (targetCollapse) {
                const inst = Collapse.getOrCreateInstance(targetCollapse);
                if (inst) inst.toggle();
            }
            return;
        }

        // F. Alert Dismiss
        const alertDismiss = e.target.closest('[data-bs-dismiss="alert"], [data-ds-dismiss="alert"], [data-dismiss="alert"]');
        if (alertDismiss) {
            e.preventDefault();
            const alertEl = alertDismiss.closest('.alert, .ds-alert');
            if (alertEl) {
                const inst = new Alert(alertEl);
                inst.close();
            }
            return;
        }

        // G. Dropdown Trigger
        const dropdownTrigger = e.target.closest('[data-bs-toggle="dropdown"], [data-ds-dropdown], [data-toggle="dropdown"]');
        if (dropdownTrigger) {
            e.preventDefault();
            const inst = new Dropdown(dropdownTrigger);
            inst.toggle();
            return;
        } else if (!e.target.closest('.dropdown-menu, .ds-dropdown-menu')) {
            // Close open dropdowns when clicking outside
            document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show').forEach(m => m.classList.remove('show'));
        }

        // H. Offcanvas Trigger
        const offcanvasTrigger = e.target.closest('[data-bs-toggle="offcanvas"], [data-ds-offcanvas], [data-ds-toggle="offcanvas"], [data-ds-toggle="drawer"], [data-toggle="offcanvas"]');
        if (offcanvasTrigger) {
            e.preventDefault();
            const targetOffcanvas = getTargetFromTrigger(offcanvasTrigger);
            if (targetOffcanvas) {
                const inst = Offcanvas.getOrCreateInstance(targetOffcanvas);
                if (inst) inst.toggle();
            }
            return;
        }

        // I. Offcanvas Dismiss
        const offcanvasDismiss = e.target.closest('[data-bs-dismiss="offcanvas"], [data-ds-dismiss="offcanvas"], [data-dismiss="offcanvas"]');
        if (offcanvasDismiss) {
            e.preventDefault();
            const activeOffcanvas = offcanvasDismiss.closest('.offcanvas, .ds-offcanvas, .ds-drawer');
            if (activeOffcanvas) {
                const inst = Offcanvas.getOrCreateInstance(activeOffcanvas);
                if (inst) inst.hide();
            }
            return;
        }
    });

    // Close modal & offcanvas on Escape
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' || e.keyCode === 27) {
            const openModals = document.querySelectorAll('.modal.show, .ds-modal.show');
            if (openModals.length > 0) {
                const topmost = openModals[openModals.length - 1];
                const inst = Modal.getOrCreateInstance(topmost);
                if (inst && inst.options.keyboard !== false) {
                    inst.hide();
                }
            }
            const openOffcanvas = document.querySelectorAll('.offcanvas.show, .ds-offcanvas.show');
            if (openOffcanvas.length > 0) {
                const topmost = openOffcanvas[openOffcanvas.length - 1];
                const inst = Offcanvas.getOrCreateInstance(topmost);
                if (inst && inst.options.keyboard !== false) {
                    inst.hide();
                }
            }
        }
    });

    /* ── 8. Fallback & Compatibility Exports ──────────────────────────────────── */
    const UI = {
        Modal,
        Tab,
        Collapse,
        Alert,
        Dropdown,
        Offcanvas,
        Drawer: Offcanvas,
        Tooltip: (window.MelodiUI && window.MelodiUI.Tooltip) ? window.MelodiUI.Tooltip : class {
            constructor() {}
            show() {}
            hide() {}
            dispose() {}
        },
        Toast: (window.MelodiUI && window.MelodiUI.Toast) ? window.MelodiUI.Toast : class {
            constructor() {}
            show() {}
            hide() {}
            dispose() {}
        }
    };

    // Drop-in Bootstrap replacement
    window.bootstrap = UI;
    window.melodi = Object.assign(window.melodi || {}, UI);
    window.mljs = Object.assign(window.mljs || {}, UI);

    // Global Theme Switcher Helper
    window.setDsTheme = function (theme) {
        if (!theme) return;
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('melodi_theme', theme);
        // Persist to user session via API/route
        try {
            fetch('/admin/design-system/set-theme?theme=' + encodeURIComponent(theme), {
                method: 'POST',
                headers: { 'X-Requested-With': 'XMLHttpRequest' }
            }).catch(function () {});
        } catch (e) {}
    };

    // Legacy helper
    window.mljs.onBeforeLeavePage = function (callback) {
        window.addEventListener("beforeunload", function (e) {
            function alertUser(message) {
                e.preventDefault();
                return message;
            }
            callback(alertUser);
        });
    };
})();