// @ts-nocheck
/**
 * Design System Component: Drawer & Offcanvas JavaScript
 */
(function (global) {
  'use strict';

  const offcanvasInstances = new WeakMap();

  class Offcanvas {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.options = Object.assign({ backdrop: true, keyboard: true }, options);
      this.isShown = false;
      this.backdropEl = null;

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
      this.isShown = true;

      if (this.options.backdrop) {
        this.backdropEl = document.createElement('div');
        this.backdropEl.className = 'offcanvas-backdrop fade';
        document.body.appendChild(this.backdropEl);
        void this.backdropEl.offsetWidth;
        this.backdropEl.classList.add('show');
        this.backdropEl.addEventListener('click', () => this.hide());
      }

      this.el.classList.add('show');
      document.body.style.overflow = 'hidden';
      this.el.dispatchEvent(new CustomEvent('shown.bs.offcanvas', { bubbles: true }));
    }

    hide() {
      if (!this.el || !this.isShown) return;
      this.isShown = false;
      this.el.classList.remove('show');

      if (this.backdropEl) {
        this.backdropEl.classList.remove('show');
        setTimeout(() => {
          if (this.backdropEl && this.backdropEl.parentNode) {
            this.backdropEl.parentNode.removeChild(this.backdropEl);
            this.backdropEl = null;
          }
        }, 250);
      }

      document.body.style.overflow = '';
      this.el.dispatchEvent(new CustomEvent('hidden.bs.offcanvas', { bubbles: true }));
    }

    toggle() {
      if (this.isShown) this.hide();
      else this.show();
    }
  }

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
