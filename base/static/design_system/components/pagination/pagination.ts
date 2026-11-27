// @ts-nocheck
/**
 * Design System Component: Pagination JavaScript
 */
(function (global) {
  'use strict';
  class Pagination {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Pagination', Pagination);
  }
})(typeof window !== 'undefined' ? window : this);
