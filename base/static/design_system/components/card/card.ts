// @ts-nocheck
/**
 * Design System Component: Card JavaScript
 */
(function (global) {
  'use strict';
  class Card {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Card', Card);
  }
})(typeof window !== 'undefined' ? window : this);
