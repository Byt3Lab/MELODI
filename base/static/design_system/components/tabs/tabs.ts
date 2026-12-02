// @ts-nocheck
/**
 * Design System Component: Tabs JavaScript
 * Commutation d'onglets dynamique avec aria-selected, roving tabindex et navigation clavier (WAI-ARIA).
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
        navList.querySelectorAll('.nav-link, .ds-nav-link, [role="tab"]').forEach((link) => {
          link.classList.remove('active');
          link.setAttribute('aria-selected', 'false');
          link.setAttribute('tabindex', '-1');
        });
      }

      this.el.classList.add('active');
      this.el.setAttribute('aria-selected', 'true');
      this.el.setAttribute('tabindex', '0');

      const targetSelector = this.el.getAttribute('data-bs-target') ||
                             this.el.getAttribute('data-ds-target') ||
                             this.el.getAttribute('href');

      if (targetSelector && targetSelector !== '#') {
        const targetPane = document.querySelector(targetSelector);
        if (targetPane) {
          const tabContent = targetPane.closest('.tab-content, .ds-tab-content');
          if (tabContent) {
            tabContent.querySelectorAll('.tab-pane.active, .ds-tab-pane.active').forEach((activePane) => {
              activePane.classList.remove('active', 'show');
            });
          }
          targetPane.classList.add('active');
          setTimeout(() => targetPane.classList.add('show'), 20);
        }
      }

      this.el.dispatchEvent(new CustomEvent('shown.bs.tab', { bubbles: true }));
      this.el.dispatchEvent(new CustomEvent('shown.ds.tab', { bubbles: true }));
    }
  }

  document.addEventListener('click', function (e) {
    const tabTrigger = e.target.closest('[data-bs-toggle="tab"], [data-ds-toggle="tab"], [data-bs-toggle="pill"], [data-ds-toggle="pill"]');
    if (tabTrigger) {
      e.preventDefault();
      const inst = Tab.getOrCreateInstance(tabTrigger);
      if (inst) inst.show();
    }
  });

  // Navigation clavier WAI-ARIA sur les onglets (Flèches gauche/droite, Home, End)
  document.addEventListener('keydown', function (e) {
    if (!['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(e.key)) return;
    const currentTab = e.target.closest('[data-bs-toggle="tab"], [data-ds-toggle="tab"], [data-bs-toggle="pill"], [data-ds-toggle="pill"], [role="tab"]');
    if (!currentTab) return;

    const tablist = currentTab.closest('.nav, .ds-nav, [role="tablist"]');
    if (!tablist) return;

    const tabs = Array.from(
      tablist.querySelectorAll('[data-bs-toggle="tab"]:not([disabled]), [data-ds-toggle="tab"]:not([disabled]), [data-bs-toggle="pill"]:not([disabled]), [data-ds-toggle="pill"]:not([disabled]), [role="tab"]:not([disabled])')
    );
    if (tabs.length < 2) return;

    const idx = tabs.indexOf(currentTab);
    if (idx === -1) return;

    e.preventDefault();
    let nextIdx = idx;
    if (e.key === 'ArrowRight') nextIdx = (idx + 1) % tabs.length;
    else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === 'Home') nextIdx = 0;
    else if (e.key === 'End') nextIdx = tabs.length - 1;

    const nextTab = tabs[nextIdx];
    const inst = Tab.getOrCreateInstance(nextTab);
    if (inst) inst.show();
    nextTab.focus();
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Tab', Tab);
  } else {
    global.Tab = Tab;
  }
})(typeof window !== 'undefined' ? window : this);
