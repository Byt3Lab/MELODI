/**
 * MELODI ERP — Central Design System Common JavaScript Engine
 * Framework UI inspiré de Bootstrap 5 — 100% Natif, Accessible et Haute Performance
 * Gère le registre global des instances, la délégation d'événements et l'initialisation automatique.
 */
(function (global) {
  'use strict';

  // 1. Registre d'instances WeakMap pour éviter toute fuite de mémoire
  const instances = {
    modal: new WeakMap(),
    collapse: new WeakMap(),
    tab: new WeakMap(),
    dropdown: new WeakMap(),
    offcanvas: new WeakMap(),
    toast: new WeakMap(),
    tooltip: new WeakMap(),
    alert: new WeakMap(),
    carousel: new WeakMap(),
    popover: new WeakMap(),
    scrollspy: new WeakMap(),
  };

  // 2. Fonctions utilitaires du moteur
  function getElement(elementOrSelector) {
    if (!elementOrSelector) return null;
    if (typeof elementOrSelector === 'string') {
      try {
        return document.querySelector(elementOrSelector) || document.getElementById(elementOrSelector);
      } catch (e) {
        return document.getElementById(elementOrSelector);
      }
    }
    return elementOrSelector instanceof Element ? elementOrSelector : null;
  }

  function getTargetFromTrigger(triggerEl) {
    if (!triggerEl) return null;
    const selector = triggerEl.getAttribute('data-ds-target') ||
                     triggerEl.getAttribute('data-bs-target') ||
                     triggerEl.getAttribute('data-target') ||
                     triggerEl.getAttribute('href');
    if (!selector || selector === '#') return null;
    return getElement(selector);
  }

  function reflow(el) {
    if (el) void el.offsetWidth;
  }

  // 3. Classe de base pour tous les composants MELODI UI
  class BaseComponent {
    constructor(elementOrSelector) {
      this.el = getElement(elementOrSelector);
      if (!this.el) return;
    }

    dispose() {
      if (this.el && this.constructor.NAME && instances[this.constructor.NAME]) {
        instances[this.constructor.NAME].delete(this.el);
      }
      this.el = null;
    }

    static getInstance(elementOrSelector) {
      const el = getElement(elementOrSelector);
      if (!el || !this.NAME || !instances[this.NAME]) return null;
      return instances[this.NAME].get(el) || null;
    }

    static getOrCreateInstance(elementOrSelector, config = {}) {
      const el = getElement(elementOrSelector);
      if (!el) return null;
      let inst = this.getInstance(el);
      if (!inst) {
        inst = new this(el, config);
      }
      return inst;
    }
  }

  // 4. Objet d'exportation central
  const MelodiUI = {
    BaseComponent,
    instances,
    getElement,
    getTargetFromTrigger,
    reflow,
    components: {}
  };

  // 5. Enregistrement d'un sous-composant JS dans le moteur
  MelodiUI.register = function (name, componentClass) {
    MelodiUI.components[name] = componentClass;
    MelodiUI[name] = componentClass;
    if (global.bootstrap) {
      global.bootstrap[name] = componentClass;
    }
  };

  // 6. Gestionnaire de raccourci global (Escape pour modales et tiroirs)
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' || e.keyCode === 27) {
      const openModals = document.querySelectorAll('.modal.show, .ds-modal.show');
      if (openModals.length > 0) {
        const topModal = openModals[openModals.length - 1];
        if (MelodiUI.components.Modal) {
          const inst = MelodiUI.components.Modal.getOrCreateInstance(topModal);
          if (inst && inst.options && inst.options.keyboard !== false) {
            inst.hide();
          }
        }
      }

      const openDrawers = document.querySelectorAll('.offcanvas.show, .ds-offcanvas.show, .ds-drawer.show');
      if (openDrawers.length > 0) {
        const topDrawer = openDrawers[openDrawers.length - 1];
        if (MelodiUI.components.Offcanvas) {
          const inst = MelodiUI.components.Offcanvas.getOrCreateInstance(topDrawer);
          if (inst) inst.hide();
        }
      }
    }
  });

  // 7. Auto-initialisation au chargement du DOM
  function autoInitAll() {
    // Tooltips auto-init
    if (MelodiUI.components.Tooltip) {
      document.querySelectorAll('[data-ds-tooltip], [data-bs-toggle="tooltip"], [data-ds-toggle="tooltip"]').forEach(el => {
        MelodiUI.components.Tooltip.getOrCreateInstance(el);
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', autoInitAll);
  } else {
    autoInitAll();
  }

  // Support des rechargements partiels HTMX
  document.addEventListener('htmx:afterSwap', autoInitAll);

  // 8. Exposition globale standardisée
  global.MelodiUI = MelodiUI;
  global.melodi = Object.assign(global.melodi || {}, MelodiUI);
  global.mljs = Object.assign(global.mljs || {}, MelodiUI);
  global.bootstrap = Object.assign(global.bootstrap || {}, MelodiUI);

})(typeof window !== 'undefined' ? window : this);
