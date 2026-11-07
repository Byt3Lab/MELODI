// @ts-nocheck
/**
 * Design System Component: Close Button JavaScript
 */
(function (global) {
  'use strict';
  class CloseButton {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('CloseButton', CloseButton);
  }
})(typeof window !== 'undefined' ? window : this);
