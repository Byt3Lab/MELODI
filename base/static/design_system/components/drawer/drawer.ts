// @ts-nocheck
/**
 * Design System Component: Drawer & Offcanvas JavaScript
 * Accessible (Escape, focus trap, restauration focus, aria-modal, role="dialog").
 */
(function (global) {
  'use strict';

  const offcanvasInstances = new WeakMap();
  const openDrawerStack = [];
  const FOCUSABLE_SELECTOR = [
    'a[href]',
    'button:not([disabled])',
    'input:not([disabled]):not([type="hidden"])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    '[tabindex]:not([tabindex="-1"])'
  ].join(', ');

  function getFocusable(container) {
    return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(
      (el) => el.offsetParent !== null || el === document.activeElement
    );
  }

  class Offcanvas {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.options = Object.assign({ backdrop: true, keyboard: true }, options);
      if (this.el.getAttribute('data-bs-keyboard') === 'false' || this.el.getAttribute('data-ds-keyboard') === 'false') {
        this.options.keyboard = false;
      }
      if (this.el.getAttribute('data-bs-backdrop') === 'false' || this.el.getAttribute('data-ds-backdrop') === 'false') {
        this.options.backdrop = false;
      }

      this.isShown = false;
      this.backdropEl = null;
      this.previouslyFocusedEl = null;

      offcanvasInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? offcanvasInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Offcanvas.getInstance(dom);
      if (!inst) inst = new Offcanvas(dom, config);
      return inst;
    }

    show() {
      if (!this.el || this.isShown) return;
      this.previouslyFocusedEl = document.activeElement;
      this.isShown = true;
      openDrawerStack.push(this);

      if (this.options.backdrop) {
        this.backdropEl = document.createElement('div');
        this.backdropEl.className = 'offcanvas-backdrop fade';
        document.body.appendChild(this.backdropEl);
        void this.backdropEl.offsetWidth;
        this.backdropEl.classList.add('show');
        this.backdropEl.addEventListener('click', () => this.hide());
      }

      this.el.setAttribute('role', 'dialog');
      this.el.setAttribute('aria-modal', 'true');
      this.el.removeAttribute('aria-hidden');
      if (!this.el.hasAttribute('tabindex')) {
        this.el.setAttribute('tabindex', '-1');
      }
      this.el.classList.add('show');
      document.body.style.overflow = 'hidden';

      const focusables = getFocusable(this.el);
      if (focusables.length > 0) {
        focusables[0].focus();
      } else {
        this.el.focus();
      }

      this.el.dispatchEvent(new CustomEvent('shown.bs.offcanvas', { bubbles: true }));
      this.el.dispatchEvent(new CustomEvent('shown.ds.drawer', { bubbles: true }));
    }

    hide() {
      if (!this.el || !this.isShown) return;
      this.isShown = false;
      const idx = openDrawerStack.lastIndexOf(this);
      if (idx !== -1) openDrawerStack.splice(idx, 1);

      this.el.classList.remove('show');
      this.el.setAttribute('aria-hidden', 'true');
      this.el.removeAttribute('aria-modal');

      if (this.backdropEl) {
        this.backdropEl.classList.remove('show');
        const bd = this.backdropEl;
        this.backdropEl = null;
        setTimeout(() => {
          if (bd && bd.parentNode) {
            bd.parentNode.removeChild(bd);
          }
        }, 250);
      }

      if (openDrawerStack.length === 0) {
        document.body.style.overflow = '';
      }

      const prevFocus = this.previouslyFocusedEl;
      this.previouslyFocusedEl = null;
      if (prevFocus && typeof prevFocus.focus === 'function' && document.contains(prevFocus)) {
        prevFocus.focus();
      }

      this.el.dispatchEvent(new CustomEvent('hidden.bs.offcanvas', { bubbles: true }));
      this.el.dispatchEvent(new CustomEvent('hidden.ds.drawer', { bubbles: true }));
    }

    toggle() {
      if (this.isShown) this.hide();
      else this.show();
    }
  }

  // Clavier : Escape + Focus Trap
  document.addEventListener('keydown', function (e) {
    if (openDrawerStack.length === 0) return;
    const topDrawer = openDrawerStack[openDrawerStack.length - 1];
    if (!topDrawer || !topDrawer.isShown || !topDrawer.el) return;

    if (e.key === 'Escape' && topDrawer.options.keyboard !== false) {
      e.preventDefault();
      topDrawer.hide();
      return;
    }

    if (e.key === 'Tab') {
      const focusables = getFocusable(topDrawer.el);
      if (focusables.length === 0) {
        e.preventDefault();
        topDrawer.el.focus();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && (document.activeElement === first || !topDrawer.el.contains(document.activeElement))) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && (document.activeElement === last || !topDrawer.el.contains(document.activeElement))) {
        e.preventDefault();
        first.focus();
      }
    }
  });

  // Écouteur global pour ouvrir/fermer offcanvas & drawers
  document.addEventListener('click', function (e) {
    const trigger = e.target.closest('[data-bs-toggle="offcanvas"], [data-ds-toggle="drawer"], [data-ds-toggle="offcanvas"]');
    if (trigger) {
      e.preventDefault();
      const selector = trigger.getAttribute('data-bs-target') || trigger.getAttribute('data-ds-target') || trigger.getAttribute('href');
      if (selector) {
        const targetEl = document.querySelector(selector);
        if (targetEl) {
          const inst = Offcanvas.getOrCreateInstance(targetEl);
          inst.toggle();
        }
      }
      return;
    }

    const dismissBtn = e.target.closest('[data-bs-dismiss="offcanvas"], [data-ds-dismiss="drawer"]');
    if (dismissBtn) {
      e.preventDefault();
      const drawer = dismissBtn.closest('.offcanvas, .ds-drawer, .ds-offcanvas');
      if (drawer) {
        const inst = Offcanvas.getOrCreateInstance(drawer);
        inst.hide();
      }
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Offcanvas', Offcanvas);
    global.MelodiUI.register('Drawer', Offcanvas);
  } else {
    global.Offcanvas = Offcanvas;
    global.Drawer = Offcanvas;
  }
})(typeof window !== 'undefined' ? window : this);
