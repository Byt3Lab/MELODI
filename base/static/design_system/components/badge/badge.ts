// @ts-nocheck
/**
 * Design System Component: Badge JavaScript
 */
(function (global) {
  'use strict';
  class Badge {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('Badge', Badge);
  }
})(typeof window !== 'undefined' ? window : this);
