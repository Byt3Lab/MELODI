// @ts-nocheck
/**
 * Design System Component: Carousel JavaScript
 * Rotation automatique, contrôles suivant/précédent et indicateurs
 */
(function (global) {
  'use strict';

  const carouselInstances = new WeakMap();

  class Carousel {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      this.options = Object.assign({
        interval: 5000,
        ride: true,
        wrap: true
      }, options);

      this.items = Array.from(this.el.querySelectorAll('.carousel-item, .ds-carousel-item'));
      this.indicators = Array.from(this.el.querySelectorAll('.carousel-indicators [data-bs-slide-to], .ds-carousel-indicators [data-ds-slide-to]'));
      this.currentIndex = this.items.findIndex(el => el.classList.contains('active'));
      if (this.currentIndex === -1 && this.items.length > 0) {
        this.currentIndex = 0;
        this.items[0].classList.add('active');
      }

      this.timer = null;
      if (this.options.ride && this.options.interval > 0) {
        this.cycle();
      }

      this.el.addEventListener('mouseenter', () => this.pause());
      this.el.addEventListener('mouseleave', () => this.cycle());

      carouselInstances.set(this.el, this);
    }

    static getInstance(el) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      return dom ? carouselInstances.get(dom) || null : null;
    }

    static getOrCreateInstance(el, config = {}) {
      const dom = typeof el === 'string' ? document.querySelector(el) : el;
      if (!dom) return null;
      let inst = Carousel.getInstance(dom);
      if (!inst) inst = new Carousel(dom, config);
      return inst;
    }

    to(index) {
      if (index < 0 || index >= this.items.length || index === this.currentIndex) return;
      this.items[this.currentIndex].classList.remove('active');
      if (this.indicators[this.currentIndex]) this.indicators[this.currentIndex].classList.remove('active');

      this.currentIndex = index;
      this.items[this.currentIndex].classList.add('active');
      if (this.indicators[this.currentIndex]) this.indicators[this.currentIndex].classList.add('active');
    }

    next() {
      const nextIndex = (this.currentIndex + 1) % this.items.length;
      this.to(nextIndex);
    }

    prev() {
      const prevIndex = (this.currentIndex - 1 + this.items.length) % this.items.length;
      this.to(prevIndex);
    }

    cycle() {
      this.pause();
      if (this.options.interval > 0) {
        this.timer = setInterval(() => this.next(), this.options.interval);
      }
    }

    pause() {
      if (this.timer) {
        clearInterval(this.timer);
        this.timer = null;
      }
    }
  }

  // Écouteur global pour les boutons prev/next et indicateurs
  document.addEventListener('click', function (e) {
    const slideBtn = e.target.closest('[data-bs-slide], [data-ds-slide]');
    if (slideBtn) {
      e.preventDefault();
      const selector = slideBtn.getAttribute('data-bs-target') || slideBtn.getAttribute('data-ds-target') || slideBtn.getAttribute('href');
      const target = document.querySelector(selector);
      if (target) {
        const inst = Carousel.getOrCreateInstance(target);
        const action = slideBtn.getAttribute('data-bs-slide') || slideBtn.getAttribute('data-ds-slide');
        if (action === 'next') inst.next();
        else if (action === 'prev') inst.prev();
      }
      return;
    }

    const indicator = e.target.closest('[data-bs-slide-to], [data-ds-slide-to]');
    if (indicator) {
      e.preventDefault();
      const selector = indicator.getAttribute('data-bs-target') || indicator.getAttribute('data-ds-target');
      const target = document.querySelector(selector);
      if (target) {
        const inst = Carousel.getOrCreateInstance(target);
        const slideIndex = parseInt(indicator.getAttribute('data-bs-slide-to') || indicator.getAttribute('data-ds-slide-to'), 10);
        inst.to(slideIndex);
      }
    }
  });

  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Carousel', Carousel);
  } else {
    global.Carousel = Carousel;
  }
})(typeof window !== 'undefined' ? window : this);
