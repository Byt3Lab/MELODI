// @ts-nocheck
/**
 * Design System Component: Popover JavaScript
 * Positionnement dynamique au clic, support dismiss on outside click
 */
(function (global) {
  'use strict';

  const popoverInstances = new WeakMap();

  class Popover {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.title = this.el.getAttribute('data-bs-title') || this.el.getAttribute('data-ds-title') || options.title || '';
      this.content = this.el.getAttribute('data-bs-content') || this.el.getAttribute('data-ds-content') || options.content || '';

      this.popoverEl = null;
      this.isShown = false;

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

    show() {
      if (this.isShown) return;
      Popover.hideAll();

      this.popoverEl = document.createElement('div');
      this.popoverEl.className = 'ds-popover fade';
      this.popoverEl.innerHTML = `
        ${this.title ? `<div class="ds-popover-header">${this.title}</div>` : ''}
        <div class="ds-popover-body">${this.content}</div>
      `;
      document.body.appendChild(this.popoverEl);

      const rect = this.el.getBoundingClientRect();
      const top = rect.top + window.scrollY - this.popoverEl.offsetHeight - 8;
      const left = rect.left + window.scrollX + (rect.width / 2) - (this.popoverEl.offsetWidth / 2);

      this.popoverEl.style.top = `${Math.max(0, top)}px`;
      this.popoverEl.style.left = `${Math.max(0, left)}px`;

      void this.popoverEl.offsetWidth;
      this.popoverEl.classList.add('show');
      this.isShown = true;
    }

    hide() {
      if (!this.isShown || !this.popoverEl) return;
      this.popoverEl.classList.remove('show');
      this.isShown = false;
      setTimeout(() => {
        if (this.popoverEl && this.popoverEl.parentNode) {
          this.popoverEl.parentNode.removeChild(this.popoverEl);
          this.popoverEl = null;
        }
      }, 150);
    }

    toggle() {
      if (this.isShown) this.hide();
      else this.show();
    }

    static hideAll() {
      document.querySelectorAll('.popover.show, .ds-popover.show').forEach(p => {
        p.classList.remove('show');
        if (p.parentNode) p.parentNode.removeChild(p);
      });
    }
  }

  // Fermeture extérieure
  document.addEventListener('click', function (e) {
    if (!e.target.closest('[data-bs-toggle="popover"], [data-ds-toggle="popover"], .popover, .ds-popover')) {
      Popover.hideAll();
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Popover', Popover);
  } else {
    global.Popover = Popover;
  }
})(typeof window !== 'undefined' ? window : this);
