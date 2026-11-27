// @ts-nocheck
/**
 * Design System Component: DataTable JavaScript
 */
(function (global) {
  'use strict';
  class DataTable {
    constructor(element) {
      this.el = typeof element === 'string' ? document.querySelector(element) : element;
    }
  }
  if (global.MelodiUI && global.MelodiUI.register) {
    global.MelodiUI.register('DataTable', DataTable);
  }
})(typeof window !== 'undefined' ? window : this);
