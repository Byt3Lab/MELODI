// @ts-nocheck
/**
 * Design System Component: Button Group JavaScript
 */
(function (global) {
  'use strict';
  class ButtonGroup {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('ButtonGroup', ButtonGroup);
  }
})(typeof window !== 'undefined' ? window : this);
