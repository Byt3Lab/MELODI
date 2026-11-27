// @ts-nocheck
/**
 * Design System Component: Breadcrumb JavaScript
 */
(function (global) {
  'use strict';
  class Breadcrumb {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Breadcrumb', Breadcrumb);
  }
})(typeof window !== 'undefined' ? window : this);
