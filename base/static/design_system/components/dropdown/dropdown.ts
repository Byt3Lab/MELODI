// @ts-nocheck
/**
 * Design System Component: Dropdown Menu JavaScript
 * Ouverture, fermeture clic extérieur et navigation clavier WAI-ARIA (Flèches, Home/End, Escape).
 */
(function (global) {
  'use strict';

  const dropdownInstances = new WeakMap();

  function getMenuItems(menu) {
    if (!menu) return [];
    return Array.from(
      menu.querySelectorAll('.dropdown-item:not(.disabled):not([disabled]), .ds-dropdown-item:not(.disabled):not([disabled]), a[href], button:not([disabled])')
    ).filter((el) => el.offsetParent !== null);
  }

  class Dropdown {
    constructor(elementOrSelector) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.menu = this.el.querySelector('.dropdown-menu, .ds-dropdown-menu');
      this.toggleBtn = this.el.querySelector('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]') || this.el;
      if (this.toggleBtn) {
        this.toggleBtn.setAttribute('aria-haspopup', 'true');
        if (!this.toggleBtn.hasAttribute('aria-expanded')) {
          this.toggleBtn.setAttribute('aria-expanded', 'false');
        }
      }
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

    show(focusFirst = false) {
      if (!this.menu) return;
      Dropdown.closeAll();
      this.menu.classList.add('show');
      if (this.toggleBtn) this.toggleBtn.setAttribute('aria-expanded', 'true');
      if (focusFirst) {
        const items = getMenuItems(this.menu);
        if (items.length > 0) items[0].focus();
      }
    }

    hide(restoreFocus = false) {
      if (!this.menu) return;
      this.menu.classList.remove('show');
      if (this.toggleBtn) {
        this.toggleBtn.setAttribute('aria-expanded', 'false');
        if (restoreFocus && typeof this.toggleBtn.focus === 'function') {
          this.toggleBtn.focus();
        }
      }
    }

    toggle() {
      if (this.menu && this.menu.classList.contains('show')) {
        this.hide(false);
      } else {
        this.show(false);
      }
    }

    static closeAll(restoreFocus = false) {
      document.querySelectorAll('.dropdown-menu.show, .ds-dropdown-menu.show').forEach((m) => {
        m.classList.remove('show');
        const parent = m.closest('.dropdown, .ds-dropdown');
        if (parent) {
          const btn = parent.querySelector('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]');
          if (btn) {
            btn.setAttribute('aria-expanded', 'false');
            if (restoreFocus && typeof btn.focus === 'function') btn.focus();
          }
        }
      });
    }
  }

  document.addEventListener('click', function (e) {
    const toggleBtn = e.target.closest('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]');
    if (toggleBtn) {
      e.preventDefault();
      const parentDropdown = toggleBtn.closest('.dropdown, .ds-dropdown') || toggleBtn.parentElement;
      const inst = Dropdown.getOrCreateInstance(parentDropdown);
      if (inst) inst.toggle();
      return;
    }

    if (!e.target.closest('.dropdown-menu, .ds-dropdown-menu')) {
      Dropdown.closeAll(false);
    }
  });

  document.addEventListener('keydown', function (e) {
    const openMenu = document.querySelector('.dropdown-menu.show, .ds-dropdown-menu.show');
    if (openMenu) {
      if (e.key === 'Escape') {
        e.preventDefault();
        Dropdown.closeAll(true);
        return;
      }
      if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) {
        const items = getMenuItems(openMenu);
        if (items.length === 0) return;
        e.preventDefault();
        const curIdx = items.indexOf(document.activeElement);
        let nextIdx = 0;
        if (e.key === 'ArrowDown') nextIdx = curIdx >= 0 ? (curIdx + 1) % items.length : 0;
        else if (e.key === 'ArrowUp') nextIdx = curIdx >= 0 ? (curIdx - 1 + items.length) % items.length : items.length - 1;
        else if (e.key === 'Home') nextIdx = 0;
        else if (e.key === 'End') nextIdx = items.length - 1;
        items[nextIdx].focus();
        return;
      }
    }

    const trigger = e.target.closest('[data-bs-toggle="dropdown"], [data-ds-toggle="dropdown"]');
    if (trigger && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      e.preventDefault();
      const parentDropdown = trigger.closest('.dropdown, .ds-dropdown') || trigger.parentElement;
      const inst = Dropdown.getOrCreateInstance(parentDropdown);
      if (inst) inst.show(true);
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Dropdown', Dropdown);
  } else {
    global.Dropdown = Dropdown;
  }
})(typeof window !== 'undefined' ? window : this);
