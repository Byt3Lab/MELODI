// @ts-nocheck
/**
 * Design System Component: Dropdown Menu JavaScript
 * Gestion de l'ouverture, fermeture sur clic extérieur et accessibilité
 */
(function (global) {
  'use strict';

  const dropdownInstances = new WeakMap();

  class Dropdown {
    constructor(elementOrSelector) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.menu = this.el.querySelector('.dropdown-menu, .ds-dropdown-menu');
      this.toggleBtn = this.el.querySelector('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]') || this.el;
      dropdownInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? dropdownInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Dropdown.getInstance(dom);
      if (!inst) inst = new Dropdown(dom);
      return inst;
    }

    show() {
      if (!this.menu) return;
      Dropdown.closeAll();
      this.menu.classList.add('show');
      if (this.toggleBtn) this.toggleBtn.setAttribute('aria-expanded', 'true');
    }

    hide() {
      if (!this.menu) return;
      this.menu.classList.remove('show');
      if (this.toggleBtn) this.toggleBtn.setAttribute('aria-expanded', 'false');
    }

    toggle() {
      if (this.menu && this.menu.classList.contains('show')) {
        this.hide();
      } else {
        this.show();
      }
    }

    static closeAll() {
      document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show').forEach(m => {
        m.classList.remove('show');
        const parent = m.closest('.dropdown, .ds-dropdown');
        if (parent) {
          const btn = parent.querySelector('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]');
          if (btn) btn.setAttribute('aria-expanded', 'false');
        }
      });
    }
  }

  // Écouteur global pour ouvrir les dropdowns et fermer sur clic extérieur
  document.addEventListener('click', function (e) {
    const toggleBtn = e.target.closest('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]');
    if (toggleBtn) {
      e.preventDefault();
      const parentDropdown = toggleBtn.closest('.dropdown, .ds-dropdown') || toggleBtn.parentElement;
      const inst = Dropdown.getOrCreateInstance(parentDropdown);
      if (inst) inst.toggle();
      return;
    }

    // Si on clique en dehors d'un menu dropdown, on ferme tout
    if (!e.target.closest('.dropdown-menu, .ds-dropdown-menu')) {
      Dropdown.closeAll();
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Dropdown', Dropdown);
  } else {
    global.Dropdown = Dropdown;
  }
})(typeof window !== 'undefined' ? window : this);
