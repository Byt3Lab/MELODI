// @ts-nocheck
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

    const FOCUSABLE_SELECTOR = [
        'a[href]',
        'button:not([disabled])',
        'input:not([disabled]):not([type="hidden"])',
        'select:not([disabled])',
        'textarea:not([disabled])',
        '[tabindex]:not([tabindex="-1"])'
    ].join(', ');

    function getFocusableElements(container) {
        if (!container) return [];
        return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(el => {
            return !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
        });
    }

    function trapFocusKeydown(container, e) {
        if (e.key !== 'Tab') return;
        const focusables = getFocusableElements(container);
        if (focusables.length === 0) {
            e.preventDefault();
            return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey) {
            if (document.activeElement === first || !container.contains(document.activeElement)) {
                e.preventDefault();
                last.focus();
            }
        } else {
            if (document.activeElement === last || !container.contains(document.activeElement)) {
                e.preventDefault();
                first.focus();
            }
        }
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

            this.previousActiveElement = document.activeElement instanceof HTMLElement ? document.activeElement : null;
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
            if (!this.el.hasAttribute('tabindex')) {
                this.el.setAttribute('tabindex', '-1');
            }
            void this.el.offsetWidth; // Reflow
            this.el.classList.add('show');

            this._focusTrapHandler = (e) => trapFocusKeydown(this.el, e);
            this.el.addEventListener('keydown', this._focusTrapHandler);

            setTimeout(() => {
                const focusables = getFocusableElements(this.el);
                if (focusables.length > 0) {
                    focusables[0].focus();
                } else {
                    this.el.focus();
                }
            }, 30);

            this.el.dispatchEvent(new CustomEvent('shown.bs.modal', { bubbles: true }));
        }

        hide() {
            if (!this.el || !this.isShown) return;
            this.el.dispatchEvent(new CustomEvent('hide.bs.modal', { bubbles: true }));

            this.isShown = false;
            if (this._focusTrapHandler) {
                this.el.removeEventListener('keydown', this._focusTrapHandler);
                this._focusTrapHandler = null;
            }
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
                    if (this.previousActiveElement && typeof this.previousActiveElement.focus === 'function') {
                        this.previousActiveElement.focus();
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
            const menu = this.el.nextElementSibling || (this.el.parentElement && this.el.parentElement.querySelector('.dropdown-menu, .ds-dropdown-menu'));
            if (menu) {
                const isShown = menu.classList.contains('show');
                // Close all other dropdowns and reset aria-expanded
                document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show').forEach(m => {
                    m.classList.remove('show');
                    const container = m.closest('.dropdown, .ds-dropdown');
                    const trig = container && container.querySelector('[data-bs-toggle="dropdown"], [data-ds-dropdown], [data-toggle="dropdown"]');
                    if (trig) trig.setAttribute('aria-expanded', 'false');
                });
                if (!isShown) {
                    menu.classList.add('show');
                    this.el.setAttribute('aria-expanded', 'true');
                } else {
                    this.el.setAttribute('aria-expanded', 'false');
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

            this.previousActiveElement = document.activeElement instanceof HTMLElement ? document.activeElement : null;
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
            if (!this.el.hasAttribute('tabindex')) {
                this.el.setAttribute('tabindex', '-1');
            }

            this._focusTrapHandler = (e) => trapFocusKeydown(this.el, e);
            this.el.addEventListener('keydown', this._focusTrapHandler);

            setTimeout(() => {
                const focusables = getFocusableElements(this.el);
                if (focusables.length > 0) {
                    focusables[0].focus();
                } else {
                    this.el.focus();
                }
            }, 50);

            this.el.dispatchEvent(new CustomEvent('shown.bs.offcanvas', { bubbles: true }));
        }

        hide() {
            if (!this.el || !this.isShown) return;
            this.el.dispatchEvent(new CustomEvent('hide.bs.offcanvas', { bubbles: true }));

            this.isShown = false;
            if (this._focusTrapHandler) {
                this.el.removeEventListener('keydown', this._focusTrapHandler);
                this._focusTrapHandler = null;
            }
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
                if (this.previousActiveElement && typeof this.previousActiveElement.focus === 'function') {
                    this.previousActiveElement.focus();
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
        } else if (!e.target.closest('.dropdown-menu, .ds-dropdown-menu, .ds-dropdown')) {
            // Close open dropdowns when clicking outside
            document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show, .ds-dropdown-menu[style*="block"]').forEach(m => {
                m.classList.remove('show');
                if (m.style.display === 'block') m.style.display = 'none';
                const container = m.closest('.dropdown, .ds-dropdown');
                const trig = container && container.querySelector('[data-bs-toggle="dropdown"], [data-ds-dropdown], [data-toggle="dropdown"]');
                if (trig) trig.setAttribute('aria-expanded', 'false');
            });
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

    // Close modal, offcanvas & dropdowns on Escape + Arrow navigation inside dropdowns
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
            document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show').forEach(m => {
                m.classList.remove('show');
                const container = m.closest('.dropdown, .ds-dropdown');
                const trig = container && container.querySelector('[data-bs-toggle="dropdown"], [data-ds-dropdown], [data-toggle="dropdown"]');
                if (trig) {
                    trig.setAttribute('aria-expanded', 'false');
                    if (typeof trig.focus === 'function') trig.focus();
                }
            });
            document.querySelectorAll('.ds-drawer-backdrop, .ds-modal-backdrop:has(.ds-modal-dialog)').forEach(el => {
                if (el.style.display !== 'none') {
                    el.style.display = 'none';
                    document.body.style.overflow = '';
                }
            });
        } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            const activeMenu = document.querySelector('.dropdown-menu.show, .ds-dropdown-menu.show');
            if (activeMenu) {
                const items = Array.from(activeMenu.querySelectorAll('.dropdown-item:not(.disabled), .ds-dropdown-item:not(.disabled)'));
                if (items.length > 0) {
                    e.preventDefault();
                    const idx = items.indexOf(document.activeElement);
                    const nextIdx = e.key === 'ArrowDown'
                        ? (idx + 1) % items.length
                        : (idx - 1 + items.length) % items.length;
                    items[nextIdx].focus();
                }
            }
        }
    });

    /* ── 8. Global Design System Component Helpers ────────────────────────────── */
    window.toggleDsDropdown = window.toggleDsDropdown || function (btn) {
        if (!btn) return;
        const container = btn.closest('.ds-dropdown, .dropdown');
        if (!container) return;
        const menu = container.querySelector('.ds-dropdown-menu, .dropdown-menu');
        if (!menu) return;
        const isVisible = menu.classList.contains('show') || menu.style.display === 'block';
        document.querySelectorAll('.ds-dropdown-menu, .dropdown-menu').forEach(m => {
            m.classList.remove('show');
            if (m.style.display === 'block') m.style.display = 'none';
        });
        if (!isVisible) {
            menu.classList.add('show');
            menu.style.display = 'block';
            btn.setAttribute('aria-expanded', 'true');
        } else {
            btn.setAttribute('aria-expanded', 'false');
        }
    };

    window.switchDsTab = window.switchDsTab || function (btn, targetId) {
        if (!btn) return;
        const container = btn.closest('.ds-tabs-container, .nav, [role="tablist"]') || btn.parentElement;
        if (container) {
            container.querySelectorAll('.ds-tab-btn, .nav-link, [role="tab"]').forEach(b => {
                b.classList.remove('active');
                b.setAttribute('aria-selected', 'false');
            });
        }
        btn.classList.add('active');
        btn.setAttribute('aria-selected', 'true');

        const root = btn.closest('.ds-tabs-container') || document;
        if (targetId) {
            root.querySelectorAll('.ds-tab-pane, .tab-pane').forEach(p => {
                p.classList.remove('active', 'show');
                p.style.display = 'none';
            });
            const target = document.getElementById('tab-' + targetId) || document.getElementById(targetId);
            if (target) {
                target.classList.add('active', 'show');
                target.style.display = 'block';
            }
        }
    };

    window.toggleDsAccordion = window.toggleDsAccordion || function (btn, bodyId, allowMultiple) {
        if (!btn) return;
        const accordion = btn.closest('.ds-accordion');
        const body = document.getElementById(bodyId);
        if (!body) return;
        const isOpen = body.style.display !== 'none' && !body.classList.contains('collapse');

        if (!allowMultiple && accordion) {
            accordion.querySelectorAll('.ds-accordion-body').forEach(b => {
                b.style.display = 'none';
            });
            accordion.querySelectorAll('.ds-accordion-header').forEach(h => {
                h.classList.remove('active');
                h.setAttribute('aria-expanded', 'false');
                const icon = h.querySelector('.ds-accordion-icon');
                if (icon) icon.style.transform = 'rotate(0deg)';
            });
        }

        if (!isOpen) {
            body.style.display = 'block';
            btn.classList.add('active');
            btn.setAttribute('aria-expanded', 'true');
            const icon = btn.querySelector('.ds-accordion-icon');
            if (icon) icon.style.transform = 'rotate(180deg)';
        } else {
            body.style.display = 'none';
            btn.classList.remove('active');
            btn.setAttribute('aria-expanded', 'false');
            const icon = btn.querySelector('.ds-accordion-icon');
            if (icon) icon.style.transform = 'rotate(0deg)';
        }
    };

    window.openDsDrawer = window.openDsDrawer || function (id) {
        const el = document.getElementById(id);
        if (!el) return;
        if (el.classList.contains('offcanvas') || el.classList.contains('ds-offcanvas')) {
            Offcanvas.getOrCreateInstance(el).show();
            return;
        }
        el.style.display = 'block';
        document.body.style.overflow = 'hidden';
    };

    window.closeDsDrawer = window.closeDsDrawer || function (id) {
        const el = document.getElementById(id);
        if (!el) return;
        if (el.classList.contains('offcanvas') || el.classList.contains('ds-offcanvas')) {
            Offcanvas.getOrCreateInstance(el).hide();
            return;
        }
        el.style.display = 'none';
        document.body.style.overflow = '';
    };

    window.openDsModal = window.openDsModal || function (id) {
        const el = document.getElementById(id);
        if (!el) return;
        if (el.classList.contains('modal') || el.classList.contains('ds-modal')) {
            Modal.getOrCreateInstance(el).show();
            return;
        }
        el.style.display = 'flex';
        el.classList.add('show');
        document.body.style.overflow = 'hidden';
    };

    window.closeDsModal = window.closeDsModal || function (id) {
        const el = document.getElementById(id);
        if (!el) return;
        if (el.classList.contains('modal') || el.classList.contains('ds-modal')) {
            Modal.getOrCreateInstance(el).hide();
            return;
        }
        el.style.display = 'none';
        el.classList.remove('show');
        document.body.style.overflow = '';
    };

    window.copyDsText = window.copyDsText || function (btn) {
        if (!btn) return;
        const text = btn.getAttribute('data-copy-text') || '';
        const successLabel = btn.getAttribute('data-success-label') || 'Copied!';
        const labelSpan = btn.querySelector('.ds-copy-label');
        const originalText = labelSpan ? labelSpan.innerText : '';
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(function () {
                if (labelSpan) labelSpan.innerText = successLabel;
                btn.classList.add('ds-btn-success');
                setTimeout(function () {
                    if (labelSpan) labelSpan.innerText = originalText;
                    btn.classList.remove('ds-btn-success');
                }, 1800);
            });
        }
    };

    window.updateDsFileName = window.updateDsFileName || function (input) {
        if (!input) return;
        const wrapper = input.closest('.ds-file-dropzone');
        if (!wrapper) return;
        const label = wrapper.querySelector('.ds-file-selected-name');
        if (!label) return;
        if (input.files && input.files.length > 0) {
            const names = Array.from(input.files).map(f => f.name).join(', ');
            label.textContent = names;
            label.style.display = 'block';
        } else {
            label.style.display = 'none';
        }
    };

    window.toggleDsTreeNode = window.toggleDsTreeNode || function (el) {
        if (!el) return;
        const li = el.closest('li');
        if (!li) return;
        const sub = li.querySelector('.ds-tree-sub');
        const toggle = el.querySelector('.ds-tree-toggle');
        if (sub) {
            const isHidden = sub.style.display === 'none';
            sub.style.display = isHidden ? 'block' : 'none';
            if (toggle) toggle.textContent = isHidden ? '▾' : '▸';
        }
    };

    window.showDsToast = window.showDsToast || function (message, variant, title) {
        if (window.MelodiUI && window.MelodiUI.Toast && typeof window.MelodiUI.Toast.notify === 'function') {
            return window.MelodiUI.Toast.notify({ message: message, variant: variant || 'info', title: title || '' });
        }
        let container = document.getElementById('ds-toast-container');
        if (!container) {
            container = document.createElement('div');
            container.id = 'ds-toast-container';
            container.style.cssText = 'position:fixed;bottom:1.25rem;right:1.25rem;z-index:1090;display:flex;flex-direction:column;gap:0.65rem;max-width:calc(100vw - 2.5rem);';
            document.body.appendChild(container);
        }
        const colors = {
            success: 'var(--ds-color-success, #10b981)',
            danger: 'var(--ds-color-danger, #ef4444)',
            warning: 'var(--ds-color-warning, #f59e0b)',
            info: 'var(--ds-color-primary, #002a4e)'
        };
        const accent = colors[variant] || colors.info;
        const toast = document.createElement('div');
        toast.className = 'ds-toast show';
        toast.style.borderLeft = '4px solid ' + accent;
        toast.innerHTML =
            '<div style="flex:1;min-width:0;">' +
            (title ? '<div style="font-weight:600;font-size:0.875rem;color:var(--ds-color-text);margin-bottom:2px;">' + title + '</div>' : '') +
            '<div style="font-size:0.8125rem;color:var(--ds-color-text-muted);">' + (message || '') + '</div>' +
            '</div>' +
            '<button type="button" class="ds-toast-close" aria-label="Close">&times;</button>';
        toast.querySelector('.ds-toast-close').addEventListener('click', () => toast.remove());
        container.appendChild(toast);
        setTimeout(() => {
            if (toast.parentNode) toast.remove();
        }, 4000);
    };

    /* ── 9. Fallback & Compatibility Exports ──────────────────────────────────── */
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
            static notify(opts = {}) {
                window.showDsToast(opts.message, opts.variant, opts.title);
            }
        }
    };

    window.melodi = Object.assign(window.melodi || {}, UI);
    window.mljs = Object.assign(window.mljs || {}, UI);

    // Global Theme Switcher Helper
    window.setDsTheme = function (theme) {
        if (!theme) return;
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('melodi_theme', theme);
        document.querySelectorAll('.ds-theme-switcher select').forEach(sel => {
            if (sel.value !== theme) sel.value = theme;
        });
        // Persist to user session via registered route
        try {
            fetch('/set-theme?theme=' + encodeURIComponent(theme), {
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