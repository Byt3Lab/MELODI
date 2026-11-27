// @ts-nocheck
/**
 * Design System Component: Navbar JavaScript
 */
(function (global) {
  'use strict';
  class Navbar {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Navbar', Navbar);
  }
})(typeof window !== 'undefined' ? window : this);
