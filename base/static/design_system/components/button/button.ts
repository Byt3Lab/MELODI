// @ts-nocheck
/**
 * Design System Component: Button JavaScript
 * Gestion des comportements interactifs (bouton de chargement, état actif/toggle)
 */
(function (global) {
  'use strict';

  class Button {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
      if (!this.el) return;
    }

    setLoading(isLoading = true, loadingText = '') {
      if (!this.el) return;
      if (isLoading) {
        this.el.dataset.originalHtml = this.el.innerHTML;
        this.el.setAttribute('disabled', 'true');
        this.el.classList.add('is-loading');
        if (loadingText) {
          this.el.innerHTML = `<span class="ds-spinner ds-spinner-sm me-2" aria-hidden="true"></span><span>${loadingText}</span>`;
        }
      } else {
        if (this.el.dataset.originalHtml) {
          this.el.innerHTML = this.el.dataset.originalHtml;
        }
        this.el.removeAttribute('disabled');
        this.el.classList.remove('is-loading');
      }
    }

    toggle() {
      if (this.el) {
        this.el.classList.toggle('active');
        const pressed = this.el.classList.contains('active');
        this.el.setAttribute('aria-pressed', pressed ? 'true' : 'false');
      }
    }
  }

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Button', Button);
  }
})(typeof window !== 'undefined' ? window : this);
