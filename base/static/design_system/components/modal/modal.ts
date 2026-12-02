// @ts-nocheck
/**
 * Design System Component: Modal JavaScript
 * Moteur natif accessible (focus trap, restauration focus, touche Échap, aria-modal).
 */
(function (global) {
  'use strict';

  const modalInstances = new WeakMap();
  const openModalStack = [];
  const FOCUSABLE_SELECTOR = [
    'a[href]',
    'button:not([disabled])',
    'input:not([disabled]):not([type="hidden"])',
    'select:not([disabled])',
    'textarea:not([disabled])',
    '[tabindex]:not([tabindex="-1"])'
  ].join(', ');

  function getElement(elementOrSelector) {
    if (!elementOrSelector) return null;
    if (typeof elementOrSelector === 'string') {
      try {
        return document.querySelector(elementOrSelector) || document.getElementById(elementOrSelector);
      } catch (e) {
        return document.getElementById(elementOrSelector);
      }
    }
    return elementOrSelector instanceof Element ? elementOrSelector : null;
  }

  function getFocusable(container) {
    return Array.from(container.querySelectorAll(FOCUSABLE_SELECTOR)).filter(
      (el) => el.offsetParent !== null || el === document.activeElement
    );
  }

  class Modal {
    constructor(elementOrId, options = {}) {
      this.el = getElement(elementOrId);
      if (!this.el) return;

      this.options = Object.assign({
        backdrop: true,
        keyboard: true
      }, options);

      const dataBackdrop = this.el.getAttribute('data-bs-backdrop') || this.el.getAttribute('data-ds-backdrop');
      if (dataBackdrop === 'static') this.options.backdrop = 'static';
      else if (dataBackdrop === 'false') this.options.backdrop = false;

      const dataKeyboard = this.el.getAttribute('data-bs-keyboard') || this.el.getAttribute('data-ds-keyboard');
      if (dataKeyboard === 'false') this.options.keyboard = false;

      this.isShown = false;
      this.backdropEl = null;
      this.previouslyFocusedEl = null;

      modalInstances.set(this.el, this);
      this.el._melodi_modal = this;
    }

    static getInstance(el) {
      const dom = getElement(el);
      return dom ? (modalInstances.get(dom) || dom._melodi_modal || null) : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = getElement(el);
      if (!dom) return null;
      let instance = Modal.getInstance(dom);
      if (!instance) {
        instance = new Modal(dom, config);
      }
      return instance;
    }

    show() {
      if (!this.el || this.isShown) return;
      this.el.dispatchEvent(new CustomEvent('show.bs.modal', { bubbles: true }));
      this.el.dispatchEvent(new CustomEvent('show.ds.modal', { bubbles: true }));

      this.previouslyFocusedEl = document.activeElement;
      this.isShown = true;
      openModalStack.push(this);
      document.body.classList.add('modal-open');

      if (this.options.backdrop !== false) {
        this.backdropEl = document.createElement('div');
        this.backdropEl.className = 'modal-backdrop fade';
        document.body.appendChild(this.backdropEl);
        void this.backdropEl.offsetWidth;
        this.backdropEl.classList.add('show');
      }

      this.el.style.display = 'block';
      this.el.removeAttribute('aria-hidden');
      this.el.setAttribute('aria-modal', 'true');
      this.el.setAttribute('role', 'dialog');
      if (!this.el.hasAttribute('tabindex')) {
        this.el.setAttribute('tabindex', '-1');
      }
      void this.el.offsetWidth;
      this.el.classList.add('show');

      // Déplacer le focus dans la modale
      const focusables = getFocusable(this.el);
      if (focusables.length > 0) {
        focusables[0].focus();
      } else {
        this.el.focus();
      }

      this.el.dispatchEvent(new CustomEvent('shown.bs.modal', { bubbles: true }));
      this.el.dispatchEvent(new CustomEvent('shown.ds.modal', { bubbles: true }));
    }

    hide() {
      if (!this.el || !this.isShown) return;
      this.el.dispatchEvent(new CustomEvent('hide.bs.modal', { bubbles: true }));
      this.el.dispatchEvent(new CustomEvent('hide.ds.modal', { bubbles: true }));

      this.isShown = false;
      const idx = openModalStack.lastIndexOf(this);
      if (idx !== -1) openModalStack.splice(idx, 1);

      this.el.classList.remove('show');
      this.el.setAttribute('aria-hidden', 'true');
      this.el.removeAttribute('aria-modal');

      if (this.backdropEl) {
        this.backdropEl.classList.remove('show');
      }

      const prevFocus = this.previouslyFocusedEl;
      this.previouslyFocusedEl = null;

      setTimeout(() => {
        if (!this.isShown) {
          this.el.style.display = 'none';
          if (this.backdropEl && this.backdropEl.parentNode) {
            this.backdropEl.parentNode.removeChild(this.backdropEl);
            this.backdropEl = null;
          }
          if (!document.querySelector('.modal.show, .ds-modal.show')) {
            document.body.classList.remove('modal-open');
          }
          if (prevFocus && typeof prevFocus.focus === 'function' && document.contains(prevFocus)) {
            prevFocus.focus();
          }
          this.el.dispatchEvent(new CustomEvent('hidden.bs.modal', { bubbles: true }));
          this.el.dispatchEvent(new CustomEvent('hidden.ds.modal', { bubbles: true }));
        }
      }, 180);
    }

    toggle() {
      if (this.isShown) this.hide();
      else this.show();
    }
  }

  // Gestion clavier globale : Escape + Focus Trap (Tab / Shift+Tab)
  document.addEventListener('keydown', function (e) {
    if (openModalStack.length === 0) return;
    const topModal = openModalStack[openModalStack.length - 1];
    if (!topModal || !topModal.isShown || !topModal.el) return;

    if (e.key === 'Escape' && topModal.options.keyboard !== false) {
      e.preventDefault();
      topModal.hide();
      return;
    }

    if (e.key === 'Tab') {
      const focusables = getFocusable(topModal.el);
      if (focusables.length === 0) {
        e.preventDefault();
        topModal.el.focus();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && (document.activeElement === first || !topModal.el.contains(document.activeElement))) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && (document.activeElement === last || !topModal.el.contains(document.activeElement))) {
        e.preventDefault();
        first.focus();
      }
    }
  });

  // Gestion des clics délégués pour ouvrir/fermer les modales
  document.addEventListener('click', function (e) {
    const trigger = e.target.closest('[data-bs-toggle="modal"], [data-ds-toggle="modal"]');
    if (trigger) {
      e.preventDefault();
      const targetSelector = trigger.getAttribute('data-bs-target') || trigger.getAttribute('data-ds-target') || trigger.getAttribute('href');
      if (targetSelector) {
        const modalEl = document.querySelector(targetSelector);
        if (modalEl) {
          const inst = Modal.getOrCreateInstance(modalEl);
          if (inst) inst.show();
        }
      }
      return;
    }

    const dismissBtn = e.target.closest('[data-bs-dismiss="modal"], [data-ds-dismiss="modal"]');
    if (dismissBtn) {
      e.preventDefault();
      const activeModal = dismissBtn.closest('.modal, .ds-modal');
      if (activeModal) {
        const inst = Modal.getOrCreateInstance(activeModal);
        if (inst) inst.hide();
      }
      return;
    }

    if (e.target.classList.contains('modal') || e.target.classList.contains('ds-modal')) {
      const inst = Modal.getInstance(e.target);
      if (inst && inst.options.backdrop !== 'static') {
        inst.hide();
      }
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Modal', Modal);
  } else {
    global.Modal = Modal;
  }
})(typeof window !== 'undefined' ? window : this);
