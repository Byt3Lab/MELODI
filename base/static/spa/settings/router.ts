// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { GeneralSettingsView } from './views/GeneralSettingsView.js';

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    {
      path: '/',
      name: 'settings-root',
      component: GeneralSettingsView,
    },
    {
      path: '/general',
      name: 'settings-general',
      component: GeneralSettingsView,
    },
    {
      path: '/services',
      name: 'settings-services',
      component: GeneralSettingsView,
    },
    {
      path: '/storage',
      name: 'settings-storage',
      component: GeneralSettingsView,
    },
    {
      path: '/cache',
      name: 'settings-cache',
      component: GeneralSettingsView,
    },
    {
      path: '/email',
      name: 'settings-email',
      component: GeneralSettingsView,
    },
    {
      path: '/currencies',
      name: 'settings-currencies',
      component: GeneralSettingsView,
    },
    {
      path: '/taxes',
      name: 'settings-taxes',
      component: GeneralSettingsView,
    },
    {
      path: '/server',
      name: 'settings-server',
      component: GeneralSettingsView,
    },
    {
      path: '/tasks',
      name: 'settings-tasks',
      component: GeneralSettingsView,
    },
    {
      path: '/websocket',
      name: 'settings-websocket',
      component: GeneralSettingsView,
    },
    {
      path: '/process-manager',
      name: 'settings-process-manager',
      component: GeneralSettingsView,
    },
    {
      path: '/hub',
      name: 'settings-hub',
      component: GeneralSettingsView,
    },
    {
      path: '*',
      name: 'settings-fallback',
      component: GeneralSettingsView,
    },
  ],
});
