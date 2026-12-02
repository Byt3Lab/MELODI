// @ts-nocheck
/**
 * Design System Component: Collapse JavaScript
 * Moteur d'accordéon et de volet repliable avec animation fluide de scrollHeight
 */
(function (global) {
  'use strict';

  const collapseInstances = new WeakMap();

  class Collapse {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.options = Object.assign({ toggle: true }, options);
      this.isTransitioning = false;
      collapseInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? collapseInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Collapse.getInstance(dom);
      if (!inst) inst = new Collapse(dom, config);
      return inst;
    }

    show() {
      if (this.isTransitioning || this.el.classList.contains('show')) return;
      this.el.dispatchEvent(new CustomEvent('show.bs.collapse', { bubbles: true }));

      this.isTransitioning = true;
      this.el.classList.remove('collapse', 'ds-collapse');
      this.el.classList.add('collapsing');
      this.el.style.height = '0px';

      void this.el.offsetHeight;
      this.el.style.height = `${this.el.scrollHeight}px`;

      setTimeout(() => {
        this.el.classList.remove('collapsing');
        this.el.classList.add('collapse', 'ds-collapse', 'show');
        this.el.style.height = '';
        this.isTransitioning = false;
        this.el.dispatchEvent(new CustomEvent('shown.bs.collapse', { bubbles: true }));
      }, 250);
    }

    hide() {
      if (this.isTransitioning || !this.el.classList.contains('show')) return;
      this.el.dispatchEvent(new CustomEvent('hide.bs.collapse', { bubbles: true }));

      this.isTransitioning = true;
      this.el.style.height = `${this.el.getBoundingClientRect().height}px`;
      void this.el.offsetHeight;

      this.el.classList.add('collapsing');
      this.el.classList.remove('collapse', 'ds-collapse', 'show');
      this.el.style.height = '0px';

      setTimeout(() => {
        this.el.classList.remove('collapsing');
        this.el.classList.add('collapse', 'ds-collapse');
        this.el.style.height = '';
        this.isTransitioning = false;
        this.el.dispatchEvent(new CustomEvent('hidden.bs.collapse', { bubbles: true }));
      }, 250);
    }

    toggle() {
      if (this.el.classList.contains('show')) {
        this.hide();
      } else {
        this.show();
      }
    }
  }

  // Écouteur global pour ouvrir/fermer les collapses et accordéons
  document.addEventListener('click', function (e) {
    const trigger = e.target.closest('[data-bs-toggle="collapse"], [data-ds-toggle="collapse"]');
    if (trigger) {
      e.preventDefault();
      const selector = trigger.getAttribute('data-bs-target') || trigger.getAttribute('data-ds-target') || trigger.getAttribute('href');
      if (selector) {
        const targetEl = document.querySelector(selector);
        if (targetEl) {
          const inst = Collapse.getOrCreateInstance(targetEl);
          const willExpand = !targetEl.classList.contains('show');
          inst.toggle();
          trigger.classList.toggle('collapsed', !willExpand);
          trigger.setAttribute('aria-expanded', willExpand ? 'true' : 'false');
        }
      }
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Collapse', Collapse);
  } else {
    global.Collapse = Collapse;
  }
})(typeof window !== 'undefined' ? window : this);
