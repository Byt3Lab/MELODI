// @ts-nocheck
/**
 * Design System Component: Popover JavaScript
 * Sécurisé (textContent), accessible (role="dialog", aria-expanded, Escape) et clampé Mobile-First.
 */
(function (global) {
  'use strict';

  const popoverInstances = new WeakMap();
  const activePopovers = new Set();
  let popoverIdCounter = 0;

  class Popover {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.title = this.el.getAttribute('data-bs-title') || this.el.getAttribute('data-ds-title') || options.title || '';
      this.content = this.el.getAttribute('data-bs-content') || this.el.getAttribute('data-ds-content') || options.content || '';
      this.popoverId = `ds-popover-${++popoverIdCounter}`;

      this.popoverEl = null;
      this.isShown = false;

      this.el.setAttribute('aria-haspopup', 'dialog');
      this.el.setAttribute('aria-expanded', 'false');

      this._onClick = (e) => {
        e.preventDefault();
        this.toggle();
      };

      this.el.addEventListener('click', this._onClick);
      popoverInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? popoverInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Popover.getInstance(dom);
      if (!inst) inst = new Popover(dom, config);
      return inst;
    }

    static hideAll() {
      activePopovers.forEach((inst) => inst.hide(false));
      document.querySelectorAll('.ds-popover').forEach((p) => p.remove());
    }

    show() {
      if (this.isShown) return;
      Popover.hideAll();

      this.popoverEl = document.createElement('div');
      this.popoverEl.id = this.popoverId;
      this.popoverEl.className = 'ds-popover fade';
      this.popoverEl.setAttribute('role', 'dialog');

      if (this.title) {
        const headerEl = document.createElement('div');
        headerEl.className = 'ds-popover-header';
        headerEl.textContent = String(this.title);
        this.popoverEl.appendChild(headerEl);
      }

      const bodyEl = document.createElement('div');
      bodyEl.className = 'ds-popover-body';
      bodyEl.textContent = String(this.content);
      this.popoverEl.appendChild(bodyEl);

      document.body.appendChild(this.popoverEl);

      const rect = this.el.getBoundingClientRect();
      const popW = this.popoverEl.offsetWidth;
      const popH = this.popoverEl.offsetHeight;
      const margin = 8;

      let top = rect.top + window.scrollY - popH - 8;
      if (rect.top - popH - 8 < margin) {
        top = rect.bottom + window.scrollY + 8;
      }
      const rawLeft = rect.left + window.scrollX + (rect.width / 2) - (popW / 2);
      const maxLeft = window.scrollX + document.documentElement.clientWidth - popW - margin;
      const left = Math.max(window.scrollX + margin, Math.min(rawLeft, maxLeft));

      this.popoverEl.style.top = `${Math.max(margin, top)}px`;
      this.popoverEl.style.left = `${left}px`;

      void this.popoverEl.offsetWidth;
      this.popoverEl.classList.add('show');
      this.isShown = true;
      this.el.setAttribute('aria-expanded', 'true');
      this.el.setAttribute('aria-controls', this.popoverId);
      activePopovers.add(this);
    }

    hide(restoreFocus = false) {
      if (!this.isShown || !this.popoverEl) return;
      this.popoverEl.classList.remove('show');
      this.isShown = false;
      activePopovers.delete(this);
      if (this.el) {
        this.el.setAttribute('aria-expanded', 'false');
        this.el.removeAttribute('aria-controls');
        if (restoreFocus && typeof this.el.focus === 'function') {
          this.el.focus();
        }
      }
      const ref = this.popoverEl;
      this.popoverEl = null;
      setTimeout(() => {
        if (ref && ref.parentNode) {
          ref.parentNode.removeChild(ref);
        }
      }, 150);
    }

    toggle() {
      if (this.isShown) this.hide(false);
      else this.show();
    }

    dispose() {
      this.hide(false);
      if (this.el) {
        this.el.removeEventListener('click', this._onClick);
        popoverInstances.delete(this.el);
      }
      this.el = null;
    }
  }

  document.addEventListener('click', function (e) {
    if (!e.target.closest('.ds-popover') && !e.target.closest('[data-bs-toggle="popover"], [data-ds-toggle="popover"]')) {
      Popover.hideAll();
    }
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && activePopovers.size > 0) {
      activePopovers.forEach((inst) => inst.hide(true));
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Popover', Popover);
  } else {
    global.Popover = Popover;
  }
})(typeof window !== 'undefined' ? window : this);
