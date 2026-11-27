// @ts-nocheck
/**
 * Design System Component: Alert JavaScript
 * Fermeture accessible et animée avec événement closed.bs.alert
 */
(function (global) {
  'use strict';

  const alertInstances = new WeakMap();

  class Alert {
    constructor(elementOrSelector) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;
      alertInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? alertInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Alert.getInstance(dom);
      if (!inst) inst = new Alert(dom);
      return inst;
    }

    close() {
      if (!this.el) return;
      this.el.dispatchEvent(new CustomEvent('close.bs.alert', { bubbles: true }));
      this.el.classList.add('fade');
      this.el.classList.remove('show');
      setTimeout(() => {
        if (this.el && this.el.parentNode) {
          this.el.parentNode.removeChild(this.el);
          this.el.dispatchEvent(new CustomEvent('closed.bs.alert', { bubbles: true }));
        }
      }, 150);
    }
  }

  // Écouteur global pour fermer les alertes
  document.addEventListener('click', function (e) {
    const dismissBtn = e.target.closest('[data-bs-dismiss="alert"], [data-ds-dismiss="alert"], .ds-alert-close');
    if (dismissBtn) {
      e.preventDefault();
      const alertEl = dismissBtn.closest('.alert, .ds-alert');
      if (alertEl) {
        const inst = Alert.getOrCreateInstance(alertEl);
        inst.close();
      }
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Alert', Alert);
  } else {
    global.Alert = Alert;
  }
})(typeof window !== 'undefined' ? window : this);
