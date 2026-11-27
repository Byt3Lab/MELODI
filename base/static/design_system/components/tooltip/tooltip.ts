// @ts-nocheck
/**
 * Design System Component: Tooltip JavaScript
 * Positionnement dynamique au survol et au focus, compatible Bootstrap [data-bs-toggle="tooltip"]
 */
(function (global) {
  'use strict';

  const tooltipInstances = new WeakMap();

  class Tooltip {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.title = this.el.getAttribute('data-ds-tooltip') ||
                   this.el.getAttribute('data-bs-title') ||
                   this.el.getAttribute('title') ||
                   '';

      if (this.el.hasAttribute('title')) {
        this.el.removeAttribute('title'); // Empêche le tooltip natif du navigateur
      }

      this.tooltipEl = null;
      this.isShown = false;

      this._onMouseEnter = () => this.show();
      this._onMouseLeave = () => this.hide();

      this.el.addEventListener('mouseenter', this._onMouseEnter);
      this.el.addEventListener('mouseleave', this._onMouseLeave);
      this.el.addEventListener('focus', this._onMouseEnter);
      this.el.addEventListener('blur', this._onMouseLeave);

      tooltipInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? tooltipInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Tooltip.getInstance(dom);
      if (!inst) inst = new Tooltip(dom, config);
      return inst;
    }

    show() {
      if (!this.title || this.isShown) return;

      this.tooltipEl = document.createElement('div');
      this.tooltipEl.className = 'ds-tooltip fade';
      this.tooltipEl.innerHTML = `<div class="ds-tooltip-inner">${this.title}</div>`;
      document.body.appendChild(this.tooltipEl);

      const rect = this.el.getBoundingClientRect();
      const top = rect.top + window.scrollY - this.tooltipEl.offsetHeight - 6;
      const left = rect.left + window.scrollX + (rect.width / 2) - (this.tooltipEl.offsetWidth / 2);

      this.tooltipEl.style.top = `${Math.max(0, top)}px`;
      this.tooltipEl.style.left = `${Math.max(0, left)}px`;

      void this.tooltipEl.offsetWidth;
      this.tooltipEl.classList.add('show');
      this.isShown = true;
    }

    hide() {
      if (!this.isShown || !this.tooltipEl) return;
      this.tooltipEl.classList.remove('show');
      this.isShown = false;
      setTimeout(() => {
        if (this.tooltipEl && this.tooltipEl.parentNode) {
          this.tooltipEl.parentNode.removeChild(this.tooltipEl);
          this.tooltipEl = null;
        }
      }, 150);
    }

    dispose() {
      this.hide();
      if (this.el) {
        this.el.removeEventListener('mouseenter', this._onMouseEnter);
        this.el.removeEventListener('mouseleave', this._onMouseLeave);
        this.el.removeEventListener('focus', this._onMouseEnter);
        this.el.removeEventListener('blur', this._onMouseLeave);
        tooltipInstances.delete(this.el);
      }
      this.el = null;
    }
  }

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Tooltip', Tooltip);
  } else {
    global.Tooltip = Tooltip;
  }
})(typeof window !== 'undefined' ? window : this);
