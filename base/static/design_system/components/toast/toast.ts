// @ts-nocheck
/**
 * Design System Component: Toast JavaScript
 * API Toast moderne, sécurisée (zéro innerHTML) et accessible (aria-live / role)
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
      this.el.dispatchEvent(new CustomEvent('shown.ds.toast', { bubbles: true }));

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
      this.el.dispatchEvent(new CustomEvent('hidden.ds.toast', { bubbles: true }));
      clearTimeout(this.timeoutId);
    }

    dispose() {
      clearTimeout(this.timeoutId);
      if (this.el) toastInstances.delete(this.el);
      this.el = null;
    }
  }

  // Helper d'affichage programmatique rapide (construction DOM sécurisée via textContent)
  Toast.notify = function ({ title = '', message = '', variant = 'info', delay = 4000, container = 'top-end' } = {}) {
    const safeContainer = String(container || 'top-end').replace(/[^a-zA-Z0-9_-]/g, '');
    const safeVariant = String(variant || 'info').replace(/[^a-zA-Z0-9_-]/g, '');

    let containerEl = document.querySelector(`.ds-toast-container.${safeContainer}`);
    if (!containerEl) {
      containerEl = document.createElement('div');
      containerEl.className = `ds-toast-container ${safeContainer}`;
      containerEl.setAttribute('aria-live', 'polite');
      containerEl.setAttribute('aria-atomic', 'false');
      document.body.appendChild(containerEl);
    }

    const toastEl = document.createElement('div');
    toastEl.className = `ds-toast ds-toast-${safeVariant}`;
    const isUrgent = safeVariant === 'danger' || safeVariant === 'error' || safeVariant === 'warning';
    toastEl.setAttribute('role', isUrgent ? 'alert' : 'status');
    toastEl.setAttribute('aria-live', isUrgent ? 'assertive' : 'polite');
    toastEl.setAttribute('aria-atomic', 'true');

    const contentEl = document.createElement('div');
    contentEl.className = 'ds-toast-content';

    if (title) {
      const titleEl = document.createElement('div');
      titleEl.className = 'ds-toast-title fw-semibold small';
      titleEl.textContent = String(title);
      contentEl.appendChild(titleEl);
    }

    const msgEl = document.createElement('div');
    msgEl.className = 'ds-toast-message small';
    msgEl.textContent = String(message ?? '');
    contentEl.appendChild(msgEl);

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'ds-toast-close';
    closeBtn.setAttribute('aria-label', 'Fermer');
    closeBtn.textContent = '✕';
    closeBtn.addEventListener('click', () => {
      toastEl.remove();
    });

    toastEl.appendChild(contentEl);
    toastEl.appendChild(closeBtn);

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
