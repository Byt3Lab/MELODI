// @ts-nocheck
/**
 * Design System Component: Toast JavaScript
 * API Toast moderne inspirée de Bootstrap 5 avec auto-hide et empilement
 */
(function (global) {
  'use strict';

  const toastInstances = new WeakMap();

  class Toast {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.options = Object.assign({
        animation: true,
        autohide: true,
        delay: 5000
      }, options);

      this.timeoutId = null;
      toastInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? toastInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Toast.getInstance(dom);
      if (!inst) inst = new Toast(dom, config);
      return inst;
    }

    show() {
      if (!this.el) return;
      this.el.classList.add('show');
      this.el.dispatchEvent(new CustomEvent('shown.bs.toast', { bubbles: true }));

      if (this.options.autohide) {
        clearTimeout(this.timeoutId);
        this.timeoutId = setTimeout(() => {
          this.hide();
        }, this.options.delay);
      }
    }

    hide() {
      if (!this.el) return;
      this.el.classList.remove('show');
      this.el.dispatchEvent(new CustomEvent('hidden.bs.toast', { bubbles: true }));
      clearTimeout(this.timeoutId);
    }

    dispose() {
      clearTimeout(this.timeoutId);
      if (this.el) toastInstances.delete(this.el);
      this.el = null;
    }
  }

  // Helper d'affichage programmatique rapide
  Toast.notify = function ({ title = '', message = '', variant = 'info', delay = 4000, container = 'top-end' }) {
    let containerEl = document.querySelector(`.ds-toast-container.${container}`);
    if (!containerEl) {
      containerEl = document.createElement('div');
      containerEl.className = `ds-toast-container ${container}`;
      document.body.appendChild(containerEl);
    }

    const toastEl = document.createElement('div');
    toastEl.className = `ds-toast ds-toast-${variant}`;
    toastEl.setAttribute('role', 'alert');
    toastEl.innerHTML = `
      <div class="ds-toast-content">
        ${title ? `<div class="ds-toast-title fw-semibold small">${title}</div>` : ''}
        <div class="ds-toast-message small">${message}</div>
      </div>
      <button type="button" class="ds-toast-close" aria-label="Fermer">✕</button>
    `;

    toastEl.querySelector('.ds-toast-close').addEventListener('click', () => {
      toastEl.remove();
    });

    containerEl.appendChild(toastEl);
    const inst = new Toast(toastEl, { autohide: true, delay });
    inst.show();

    setTimeout(() => {
      if (toastEl.parentNode) toastEl.remove();
    }, delay + 500);

    return inst;
  };

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Toast', Toast);
  } else {
    global.Toast = Toast;
  }
})(typeof window !== 'undefined' ? window : this);
