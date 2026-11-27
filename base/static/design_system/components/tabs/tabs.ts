// @ts-nocheck
/**
 * Design System Component: Tabs JavaScript
 * Commutation d'onglets dynamique avec gestion aria-selected et événements
 */
(function (global) {
  'use strict';

  const tabInstances = new WeakMap();

  class Tab {
    constructor(elementOrSelector) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;
      tabInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? tabInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Tab.getInstance(dom);
      if (!inst) inst = new Tab(dom);
      return inst;
    }

    show() {
      if (!this.el || this.el.classList.contains('active')) return;

      const navList = this.el.closest('.nav, .ds-nav, [role="tablist"]');
      if (navList) {
        navList.querySelectorAll('.nav-link.active, .ds-nav-link.active').forEach(activeLink => {
          activeLink.classList.remove('active');
          activeLink.setAttribute('aria-selected', 'false');
        });
      }

      this.el.classList.add('active');
      this.el.setAttribute('aria-selected', 'true');

      const targetSelector = this.el.getAttribute('data-bs-target') ||
                             this.el.getAttribute('data-ds-target') ||
                             this.el.getAttribute('href');

      if (targetSelector && targetSelector !== '#') {
        const targetPane = document.querySelector(targetSelector);
        if (targetPane) {
          const tabContent = targetPane.closest('.tab-content, .ds-tab-content');
          if (tabContent) {
            tabContent.querySelectorAll('.tab-pane.active, .ds-tab-pane.active').forEach(activePane => {
              activePane.classList.remove('active', 'show');
            });
          }
          targetPane.classList.add('active');
          setTimeout(() => targetPane.classList.add('show'), 20);
        }
      }

      this.el.dispatchEvent(new CustomEvent('shown.bs.tab', { bubbles: true }));
    }
  }

  // Écouteur global pour l'activation d'onglets au clic
  document.addEventListener('click', function (e) {
    const tabTrigger = e.target.closest('[data-bs-toggle="tab"], [data-ds-toggle="tab"], [data-bs-toggle="pill"], [data-ds-toggle="pill"]');
    if (tabTrigger) {
      e.preventDefault();
      const inst = Tab.getOrCreateInstance(tabTrigger);
      if (inst) inst.show();
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Tab', Tab);
  } else {
    global.Tab = Tab;
  }
})(typeof window !== 'undefined' ? window : this);
