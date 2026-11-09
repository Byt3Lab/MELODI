// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { GeneralSettingsView } from './views/GeneralSettingsView.js';
import { OrgSettingsView } from './views/OrgSettingsView.js';
import { WebSitesSettingsView } from './views/WebSitesSettingsView.js';
import { AuthExtensionsSettingsView } from './views/AuthExtensionsSettingsView.js';
import { ServicesSettingsView } from './views/ServicesSettingsView.js';
import { StorageSettingsView } from './views/StorageSettingsView.js';
import { CacheSettingsView } from './views/CacheSettingsView.js';
import { TasksSettingsView } from './views/TasksSettingsView.js';
import { EmailSettingsView } from './views/EmailSettingsView.js';
import { CurrenciesSettingsView } from './views/CurrenciesSettingsView.js';
import { TaxesSettingsView } from './views/TaxesSettingsView.js';
import { HubSettingsView } from './views/HubSettingsView.js';
import { GeoSettingsView } from './views/GeoSettingsView.js';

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
      path: '/organization',
      name: 'settings-organization',
      component: OrgSettingsView,
    },
    {
      path: '/websites',
      name: 'settings-websites',
      component: WebSitesSettingsView,
    },
    {
      path: '/auth-extensions',
      name: 'settings-auth-extensions',
      component: AuthExtensionsSettingsView,
    },
    {
      path: '/services',
      name: 'settings-services',
      component: ServicesSettingsView,
    },
    {
      path: '/process-manager',
      name: 'settings-process-manager',
      component: ServicesSettingsView,
    },
    {
      path: '/websocket',
      name: 'settings-websocket',
      component: ServicesSettingsView,
    },
    {
      path: '/server',
      name: 'settings-server',
      component: ServicesSettingsView,
    },
    {
      path: '/storage',
      name: 'settings-storage',
      component: StorageSettingsView,
    },
    {
      path: '/cache',
      name: 'settings-cache',
      component: CacheSettingsView,
    },
    {
      path: '/tasks',
      name: 'settings-tasks',
      component: TasksSettingsView,
    },
    {
      path: '/email',
      name: 'settings-email',
      component: EmailSettingsView,
    },
    {
      path: '/currencies',
      name: 'settings-currencies',
      component: CurrenciesSettingsView,
    },
    {
      path: '/taxes',
      name: 'settings-taxes',
      component: TaxesSettingsView,
    },
    {
      path: '/geo',
      name: 'settings-geo',
      component: GeoSettingsView,
    },
    {
      path: '/hub',
      name: 'settings-hub',
      component: HubSettingsView,
    },
    {
      path: '*',
      name: 'settings-fallback',
      component: GeneralSettingsView,
    },
  ],
});
