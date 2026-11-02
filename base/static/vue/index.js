/**
 * MELODI Vue 3 Integration Bridge
 * 
 * Standalone ESM build combining Vue 3 and Vue Router 4 for MELODI ERP.
 * Zero-build step, 100% native in-browser execution with Jinja2 i18n support.
 */

import * as Vue from './vue.esm-browser.prod.js';
import * as VueRouter from './vue-router.esm-browser.prod.js';

/**
 * Creates a Vue application pre-configured for MELODI.
 * Sets delimiters to `[['[[', ']]']]` to completely prevent any clash with Jinja2 `{{ ... }}` syntax.
 * 
 * @param {Object} rootComponent Vue root component definition or Options API object
 * @param {Object} [rootProps] Optional root props
 * @returns {import('vue').App} Pre-configured Vue App instance
 */
export function createMelodiApp(rootComponent, rootProps) {
    const app = Vue.createApp(rootComponent, rootProps);
    // Jinja2 uses {{ ... }}, so Vue uses [[ ... ]]
    app.config.compilerOptions.delimiters = ['[[', ']]'];
    return app;
}

/**
 * Creates a global shared reactive store using Vue 3's reactive proxy.
 * Eliminates the need for external state management libraries like Pinia.
 * 
 * @param {Object} initialState Initial state object
 * @returns {Object} Reactive state proxy
 */
export function createStore(initialState = {}) {
    return Vue.reactive(initialState);
}

// Re-export all standard Vue 3 and Vue Router APIs
export * from './vue.esm-browser.prod.js';
export * from './vue-router.esm-browser.prod.js';
