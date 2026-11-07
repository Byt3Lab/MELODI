// @ts-nocheck
/**
 * Design System Component: Progress Bar JavaScript
 */
(function (global) {
  'use strict';
  class ProgressBar {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
    setValue(percent) {
      if (!this.el) return;
      const bar = this.el.classList.contains('progress-bar') ? this.el : this.el.querySelector('.progress-bar, .ds-progress-bar');
      if (bar) {
        bar.style.width = `${percent}%`;
        bar.setAttribute('aria-valuenow', percent);
      }
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('ProgressBar', ProgressBar);
  }
})(typeof window !== 'undefined' ? window : this);
