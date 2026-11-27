// @ts-nocheck
/**
 * Design System Component: List Group JavaScript
 */
(function (global) {
  'use strict';
  class ListGroup {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('ListGroup', ListGroup);
  }
})(typeof window !== 'undefined' ? window : this);
