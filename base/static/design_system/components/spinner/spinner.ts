// @ts-nocheck
/**
 * Design System Component: Spinners JavaScript
 */
(function (global) {
  'use strict';
  class Spinner {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Spinner', Spinner);
  }
})(typeof window !== 'undefined' ? window : this);
