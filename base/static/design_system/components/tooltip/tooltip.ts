// @ts-nocheck
/**
 * Design System Component: Tooltip JavaScript
 * Sécurisé (textContent), accessible (role="tooltip", aria-describedby, Escape) et clampé Mobile-First.
 */
(function (global) {
  'use strict';

  const tooltipInstances = new WeakMap();
  let tooltipIdCounter = 0;

  class Tooltip {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.title = this.el.getAttribute('data-ds-tooltip') ||
                   this.el.getAttribute('data-bs-title') ||
                   this.el.getAttribute('title') ||
                   options.title ||
                   '';

      if (this.el.hasAttribute('title')) {
        this.el.removeAttribute('title');
      }

      this.tooltipId = `ds-tooltip-${++tooltipIdCounter}`;
      this.tooltipEl = null;
      this.isShown = false;

      this._onMouseEnter = () => this.show();
      this._onMouseLeave = () => this.hide();
      this._onKeyDown = (e) => {
        if (e.key === 'Escape' && this.isShown) {
          this.hide();
        }
      };

      this.el.addEventListener('mouseenter', this._onMouseEnter);
      this.el.addEventListener('mouseleave', this._onMouseLeave);
      this.el.addEventListener('focus', this._onMouseEnter);
      this.el.addEventListener('blur', this._onMouseLeave);
      this.el.addEventListener('keydown', this._onKeyDown);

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
      this.tooltipEl.id = this.tooltipId;
      this.tooltipEl.className = 'ds-tooltip fade';
      this.tooltipEl.setAttribute('role', 'tooltip');

      const innerEl = document.createElement('div');
      innerEl.className = 'ds-tooltip-inner';
      innerEl.textContent = String(this.title);
      this.tooltipEl.appendChild(innerEl);

      document.body.appendChild(this.tooltipEl);
      this.el.setAttribute('aria-describedby', this.tooltipId);

      const rect = this.el.getBoundingClientRect();
      const tipW = this.tooltipEl.offsetWidth;
      const tipH = this.tooltipEl.offsetHeight;
      const margin = 8;

      let top = rect.top + window.scrollY - tipH - 6;
      if (rect.top - tipH - 6 < margin) {
        top = rect.bottom + window.scrollY + 6;
      }
      const rawLeft = rect.left + window.scrollX + (rect.width / 2) - (tipW / 2);
      const maxLeft = window.scrollX + document.documentElement.clientWidth - tipW - margin;
      const left = Math.max(window.scrollX + margin, Math.min(rawLeft, maxLeft));

      this.tooltipEl.style.top = `${Math.max(margin, top)}px`;
      this.tooltipEl.style.left = `${left}px`;

      void this.tooltipEl.offsetWidth;
      this.tooltipEl.classList.add('show');
      this.isShown = true;
    }

    hide() {
      if (!this.isShown || !this.tooltipEl) return;
      this.tooltipEl.classList.remove('show');
      this.isShown = false;
      if (this.el && this.el.getAttribute('aria-describedby') === this.tooltipId) {
        this.el.removeAttribute('aria-describedby');
      }
      const ref = this.tooltipEl;
      this.tooltipEl = null;
      setTimeout(() => {
        if (ref && ref.parentNode) {
          ref.parentNode.removeChild(ref);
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
        this.el.removeEventListener('keydown', this._onKeyDown);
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
