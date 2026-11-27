// @ts-nocheck
/**
 * MELODI ERP — Registre Global des Composants Réactifs MelodiJS
 * Conforme aux standards AGENTS.md §8.5 & §8.6.
 *
 * Exporte l'ensemble des composants UI de filtre et de sélection du module base,
 * et les déclare globalement dans window.melodi.components pour un usage immédiat
 * dans n'importe quel template Jinja2 ou vue SPA MelodiJS.
 */

import { MelodiBranchSelect } from './melodi-branch-select.js';
import { MelodiGeoCascade } from './melodi-geo-cascade.js';
import { MelodiCountrySelect } from './melodi-country-select.js';
import { MelodiRegionSelect } from './melodi-region-select.js';
import { MelodiCitySelect } from './melodi-city-select.js';
import { MelodiCurrencySelect } from './melodi-currency-select.js';
import { MelodiLanguageSelect } from './melodi-language-select.js';
import { MelodiContactSelect } from './melodi-contact-select.js';
import { MelodiMediaPicker } from './melodi-media-picker.js';

// Répertoire des composants globaux
export const melodiGlobalComponents = {
  // Sélecteurs d'Agences / Succursales
  'melodi-branch-select': MelodiBranchSelect,
  MelodiBranchSelect,

  // Sélecteurs Géographiques
  'melodi-geo-cascade': MelodiGeoCascade,
  MelodiGeoCascade,
  'melodi-country-select': MelodiCountrySelect,
  MelodiCountrySelect,
  'melodi-region-select': MelodiRegionSelect,
  MelodiRegionSelect,
  'melodi-city-select': MelodiCitySelect,
  MelodiCitySelect,

  // Sélecteurs Financiers & Devises
  'melodi-currency-select': MelodiCurrencySelect,
  MelodiCurrencySelect,

  // Sélecteurs de Langues
  'melodi-language-select': MelodiLanguageSelect,
  MelodiLanguageSelect,

  // Sélecteurs de Contacts & Médias
  'melodi-contact-select': MelodiContactSelect,
  MelodiContactSelect,
  'melodi-media-picker': MelodiMediaPicker,
  MelodiMediaPicker,
};

// Plugin MelodiJS officiel
export const MelodiComponentsPlugin = {
  install(app: any) {
    if (app && app.components) {
      Object.assign(app.components, melodiGlobalComponents);
    }
  },
};

// Auto-enregistrement global dans l'environnement navigateur
if (typeof window !== 'undefined') {
  window.melodi = window.melodi || {};
  window.melodi.components = Object.assign(window.melodi.components || {}, melodiGlobalComponents);
  window.MelodiComponentsPlugin = MelodiComponentsPlugin;

  // Extension transparente de createApp pour injecter systématiquement les composants globaux
  if (window.melodi.createApp) {
    const _origCreateApp = window.melodi.createApp;
    window.melodi.createApp = function (options = {}) {
      options.components = Object.assign({}, window.melodi.components, options.components || {});
      return _origCreateApp(options);
    };
  }

  // Émission d'un événement signalant la disponibilité des composants
  if (typeof document !== 'undefined') {
    document.dispatchEvent(new CustomEvent('melodi:components:ready', { detail: melodiGlobalComponents }));
  }
}

// Re-exports nommés individuels
export {
  MelodiBranchSelect,
  MelodiGeoCascade,
  MelodiCountrySelect,
  MelodiRegionSelect,
  MelodiCitySelect,
  MelodiCurrencySelect,
  MelodiLanguageSelect,
  MelodiContactSelect,
  MelodiMediaPicker,
};

export default melodiGlobalComponents;
