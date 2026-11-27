// @ts-nocheck
/**
 * Design System Component: ScrollSpy JavaScript
 * Met en surbrillance les liens de navigation selon la position de défilement
 */
(function (global) {
  'use strict';

  const scrollspyInstances = new WeakMap();

  class ScrollSpy {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.targetSelector = this.el.getAttribute('data-bs-target') || this.el.getAttribute('data-ds-target') || options.target;
      this.targetNav = document.querySelector(this.targetSelector);
      this.offset = options.offset || 10;

      if (!this.targetNav) return;

      this._onScroll = () => this.refresh();
      this.el.addEventListener('scroll', this._onScroll);
      scrollspyInstances.set(this.el, this);
      this.refresh();
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? scrollspyInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = ScrollSpy.getInstance(dom);
      if (!inst) inst = new ScrollSpy(dom, config);
      return inst;
    }

    refresh() {
      if (!this.targetNav) return;
      const links = Array.from(this.targetNav.querySelectorAll('a[href^="#"]'));
      const scrollTop = this.el === window ? window.scrollY : this.el.scrollTop;

      let activeLink = null;
      for (const link of links) {
        const id = link.getAttribute('href');
        const section = document.querySelector(id);
        if (section) {
          const top = section.offsetTop - this.offset;
          if (scrollTop >= top) {
            activeLink = link;
          }
        }
      }

      if (activeLink) {
        links.forEach(l => l.classList.remove('active'));
        activeLink.classList.add('active');
      }
    }
  }

  // Auto-init scrollspy
  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-bs-spy="scroll"], [data-ds-spy="scroll"]').forEach(el => {
      ScrollSpy.getOrCreateInstance(el);
    });
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('ScrollSpy', ScrollSpy);
  } else {
    global.ScrollSpy = ScrollSpy;
  }
})(typeof window !== 'undefined' ? window : this);
