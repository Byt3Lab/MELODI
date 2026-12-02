// @ts-nocheck
/**
 * Design System Component: Carousel JavaScript
 * Mobile-First (swipe tactile), accessible (clavier, aria-current, focusin pause, prefers-reduced-motion).
 */
(function (global) {
  'use strict';

  const carouselInstances = new WeakMap();

  function prefersReducedMotion() {
    return typeof window !== 'undefined' &&
      typeof window.matchMedia === 'function' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  class Carousel {
    constructor(elementOrSelector, options = {}) {
      this.el = typeof elementOrSelector === 'string' ? document.querySelector(elementOrSelector) : elementOrSelector;
      if (!this.el) return;

      const attrInterval = parseInt(this.el.getAttribute('data-bs-interval') || this.el.getAttribute('data-ds-interval') || '', 10);
      this.options = Object.assign({
        interval: Number.isFinite(attrInterval) ? attrInterval : 5000,
        ride: true,
        wrap: true
      }, options);

      this.items = Array.from(this.el.querySelectorAll('.carousel-item, .ds-carousel-item'));
      this.indicators = Array.from(this.el.querySelectorAll('.carousel-indicators [data-bs-slide-to], .ds-carousel-indicators [data-ds-slide-to]'));
      this.currentIndex = this.items.findIndex((el) => el.classList.contains('active'));
      if (this.currentIndex === -1 && this.items.length > 0) {
        this.currentIndex = 0;
        this.items[0].classList.add('active');
      }

      this.timer = null;
      if (this.options.ride && this.options.interval > 0 && !prefersReducedMotion()) {
        this.cycle();
      }

      this.el.addEventListener('mouseenter', () => this.pause());
      this.el.addEventListener('mouseleave', () => this.cycle());
      this.el.addEventListener('focusin', () => this.pause());
      this.el.addEventListener('focusout', () => this.cycle());

      // Clavier (Flèches gauche/droite)
      this.el.addEventListener('keydown', (e) => {
        if (e.key === 'ArrowRight') {
          e.preventDefault();
          this.next();
        } else if (e.key === 'ArrowLeft') {
          e.preventDefault();
          this.prev();
        }
      });

      // Swipe tactile Mobile-First
      this._touchStartX = null;
      this.el.addEventListener('touchstart', (e) => {
        if (e.touches && e.touches.length === 1) {
          this._touchStartX = e.touches[0].clientX;
          this.pause();
        }
      }, { passive: true });
      this.el.addEventListener('touchend', (e) => {
        if (this._touchStartX !== null && e.changedTouches && e.changedTouches.length === 1) {
          const dx = e.changedTouches[0].clientX - this._touchStartX;
          if (Math.abs(dx) >= 40) {
            if (dx < 0) this.next();
            else this.prev();
          }
        }
        this._touchStartX = null;
        this.cycle();
      }, { passive: true });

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
      if (this.indicators[this.currentIndex]) {
        this.indicators[this.currentIndex].classList.remove('active');
        this.indicators[this.currentIndex].setAttribute('aria-current', 'false');
      }

      this.currentIndex = index;
      this.items[this.currentIndex].classList.add('active');
      if (this.indicators[this.currentIndex]) {
        this.indicators[this.currentIndex].classList.add('active');
        this.indicators[this.currentIndex].setAttribute('aria-current', 'true');
      }
      this.el.dispatchEvent(new CustomEvent('slid.ds.carousel', { detail: { index }, bubbles: true }));
    }

    next() {
      if (this.items.length === 0) return;
      const nextIndex = (this.currentIndex + 1) % this.items.length;
      this.to(nextIndex);
    }

    prev() {
      if (this.items.length === 0) return;
      const prevIndex = (this.currentIndex - 1 + this.items.length) % this.items.length;
      this.to(prevIndex);
    }

    cycle() {
      this.pause();
      if (this.options.interval > 0 && !prefersReducedMotion()) {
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
