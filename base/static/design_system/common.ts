// @ts-nocheck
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

      // Close standalone .ds-drawer-backdrop or .ds-modal-backdrop
      document.querySelectorAll('.ds-drawer-backdrop, .ds-modal-backdrop:has(.ds-modal-dialog)').forEach(el => {
        if (el.style.display !== 'none') {
          el.style.display = 'none';
          document.body.style.overflow = '';
        }
      });

      // Close command palette if open
      const palette = document.getElementById('ds-command-palette');
      if (palette && palette.style.display !== 'none') {
        palette.style.display = 'none';
      }
    }

    // Ctrl+K / Cmd+K for Command Palette
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      const palette = document.getElementById('ds-command-palette');
      if (palette) {
        e.preventDefault();
        if (typeof global.openCommandPalette === 'function') {
          global.openCommandPalette();
        }
      }
    }
  });

  // 7. Fonctions globales utilisées par les templates du Design System
  global.toggleDsDropdown = global.toggleDsDropdown || function (btn) {
    if (!btn) return;
    const container = btn.closest('.ds-dropdown, .dropdown');
    if (!container) return;
    const menu = container.querySelector('.ds-dropdown-menu, .dropdown-menu');
    if (!menu) return;
    const isVisible = menu.classList.contains('show') || menu.style.display === 'block';
    document.querySelectorAll('.ds-dropdown-menu, .dropdown-menu').forEach(m => {
      m.classList.remove('show');
      if (m.style.display === 'block') m.style.display = 'none';
    });
    if (!isVisible) {
      menu.classList.add('show');
      menu.style.display = 'block';
      btn.setAttribute('aria-expanded', 'true');
    } else {
      btn.setAttribute('aria-expanded', 'false');
    }
  };

  global.switchDsTab = global.switchDsTab || function (btn, targetId) {
    if (!btn) return;
    const container = btn.closest('.ds-tabs-container, .nav, [role="tablist"]') || btn.parentElement;
    if (container) {
      container.querySelectorAll('.ds-tab-btn, .nav-link, [role="tab"]').forEach(b => {
        b.classList.remove('active');
        b.setAttribute('aria-selected', 'false');
      });
    }
    btn.classList.add('active');
    btn.setAttribute('aria-selected', 'true');

    const root = btn.closest('.ds-tabs-container') || document;
    if (targetId) {
      root.querySelectorAll('.ds-tab-pane, .tab-pane').forEach(p => {
        p.classList.remove('active', 'show');
        p.style.display = 'none';
      });
      const target = document.getElementById('tab-' + targetId) || document.getElementById(targetId);
      if (target) {
        target.classList.add('active', 'show');
        target.style.display = 'block';
      }
    }
  };

  global.toggleDsAccordion = global.toggleDsAccordion || function (btn, bodyId, allowMultiple) {
    if (!btn) return;
    const accordion = btn.closest('.ds-accordion');
    const body = document.getElementById(bodyId);
    if (!body) return;
    const isOpen = body.style.display !== 'none' && !body.classList.contains('collapse');

    if (!allowMultiple && accordion) {
      accordion.querySelectorAll('.ds-accordion-body').forEach(b => {
        b.style.display = 'none';
      });
      accordion.querySelectorAll('.ds-accordion-header').forEach(h => {
        h.classList.remove('active');
        h.setAttribute('aria-expanded', 'false');
        const icon = h.querySelector('.ds-accordion-icon');
        if (icon) icon.style.transform = 'rotate(0deg)';
      });
    }

    if (!isOpen) {
      body.style.display = 'block';
      btn.classList.add('active');
      btn.setAttribute('aria-expanded', 'true');
      const icon = btn.querySelector('.ds-accordion-icon');
      if (icon) icon.style.transform = 'rotate(180deg)';
    } else {
      body.style.display = 'none';
      btn.classList.remove('active');
      btn.setAttribute('aria-expanded', 'false');
      const icon = btn.querySelector('.ds-accordion-icon');
      if (icon) icon.style.transform = 'rotate(0deg)';
    }
  };

  global.openDsDrawer = global.openDsDrawer || function (id) {
    const el = document.getElementById(id);
    if (!el) return;
    if (el.classList.contains('offcanvas') || el.classList.contains('ds-offcanvas')) {
      if (MelodiUI.components.Offcanvas) {
        MelodiUI.components.Offcanvas.getOrCreateInstance(el).show();
        return;
      }
    }
    el.style.display = 'block';
    document.body.style.overflow = 'hidden';
  };

  global.closeDsDrawer = global.closeDsDrawer || function (id) {
    const el = document.getElementById(id);
    if (!el) return;
    if (el.classList.contains('offcanvas') || el.classList.contains('ds-offcanvas')) {
      if (MelodiUI.components.Offcanvas) {
        MelodiUI.components.Offcanvas.getOrCreateInstance(el).hide();
        return;
      }
    }
    el.style.display = 'none';
    document.body.style.overflow = '';
  };

  global.openDsModal = global.openDsModal || function (id) {
    const el = document.getElementById(id);
    if (!el) return;
    if (el.classList.contains('modal') || el.classList.contains('ds-modal')) {
      if (MelodiUI.components.Modal) {
        MelodiUI.components.Modal.getOrCreateInstance(el).show();
        return;
      }
      if (global.bootstrap && global.bootstrap.Modal) {
        global.bootstrap.Modal.getOrCreateInstance(el).show();
        return;
      }
    }
    el.style.display = 'flex';
    el.classList.add('show');
    document.body.style.overflow = 'hidden';
  };

  global.closeDsModal = global.closeDsModal || function (id) {
    const el = document.getElementById(id);
    if (!el) return;
    if (el.classList.contains('modal') || el.classList.contains('ds-modal')) {
      if (MelodiUI.components.Modal) {
        MelodiUI.components.Modal.getOrCreateInstance(el).hide();
        return;
      }
      if (global.bootstrap && global.bootstrap.Modal) {
        global.bootstrap.Modal.getOrCreateInstance(el).hide();
        return;
      }
    }
    el.style.display = 'none';
    el.classList.remove('show');
    document.body.style.overflow = '';
  };

  global.copyDsText = global.copyDsText || function (btn) {
    if (!btn) return;
    const text = btn.getAttribute('data-copy-text') || '';
    const successLabel = btn.getAttribute('data-success-label') || 'Copied!';
    const labelSpan = btn.querySelector('.ds-copy-label');
    const originalText = labelSpan ? labelSpan.innerText : '';
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () {
        if (labelSpan) labelSpan.innerText = successLabel;
        btn.classList.add('ds-btn-success');
        setTimeout(function () {
          if (labelSpan) labelSpan.innerText = originalText;
          btn.classList.remove('ds-btn-success');
        }, 1800);
      });
    }
  };

  global.updateDsFileName = global.updateDsFileName || function (input) {
    if (!input) return;
    const wrapper = input.closest('.ds-file-dropzone');
    if (!wrapper) return;
    const label = wrapper.querySelector('.ds-file-selected-name');
    if (!label) return;
    if (input.files && input.files.length > 0) {
      const names = Array.from(input.files).map(f => f.name).join(', ');
      label.textContent = names;
      label.style.display = 'block';
    } else {
      label.style.display = 'none';
    }
  };

  global.toggleDsTreeNode = global.toggleDsTreeNode || function (el) {
    if (!el) return;
    const li = el.closest('li');
    if (!li) return;
    const sub = li.querySelector('.ds-tree-sub');
    const toggle = el.querySelector('.ds-tree-toggle');
    if (sub) {
      const isHidden = sub.style.display === 'none';
      sub.style.display = isHidden ? 'block' : 'none';
      if (toggle) toggle.textContent = isHidden ? '▾' : '▸';
    }
  };

  global.openCommandPalette = global.openCommandPalette || function () {
    const el = document.getElementById('ds-command-palette');
    if (el) {
      el.style.display = 'flex';
      const input = document.getElementById('ds-command-input');
      if (input) input.focus();
    }
  };

  global.closeCommandPalette = global.closeCommandPalette || function () {
    const el = document.getElementById('ds-command-palette');
    if (el) el.style.display = 'none';
  };

  // 8. Auto-initialisation au chargement du DOM
  function autoInitAll() {
    // Tooltips auto-init
    if (MelodiUI.components.Tooltip) {
      document.querySelectorAll('[data-ds-tooltip], [data-bs-toggle="tooltip"], [data-ds-toggle="tooltip"]').forEach(el => {
        MelodiUI.components.Tooltip.getOrCreateInstance(el);
      });
    }

    // File dropzones drag & drop
    document.querySelectorAll('.ds-file-dropzone').forEach(zone => {
      if (zone._dsDropInit) return;
      zone._dsDropInit = true;
      const input = zone.querySelector('input[type="file"]');
      ['dragenter', 'dragover'].forEach(evt => {
        zone.addEventListener(evt, e => {
          e.preventDefault();
          e.stopPropagation();
          zone.classList.add('dragover');
        });
      });
      ['dragleave', 'drop'].forEach(evt => {
        zone.addEventListener(evt, e => {
          e.preventDefault();
          e.stopPropagation();
          zone.classList.remove('dragover');
        });
      });
      zone.addEventListener('drop', e => {
        if (input && e.dataTransfer && e.dataTransfer.files.length) {
          input.files = e.dataTransfer.files;
          global.updateDsFileName(input);
        }
      });
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', autoInitAll);
  } else {
    autoInitAll();
  }

  // Support des rechargements partiels HTMX
  document.addEventListener('htmx:afterSwap', autoInitAll);

  // 9. Exposition globale standardisée
  global.MelodiUI = MelodiUI;
  global.melodi = Object.assign(global.melodi || {}, MelodiUI);
  global.mljs = Object.assign(global.mljs || {}, MelodiUI);
  global.bootstrap = Object.assign(global.bootstrap || {}, MelodiUI);

})(typeof window !== 'undefined' ? window : this);
