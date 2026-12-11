// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { GeneralSettingsView } from './views/GeneralSettingsView.js';
import { WebSitesSettingsView } from './views/WebSitesSettingsView.js';
import { AuthExtensionsSettingsView } from './views/AuthExtensionsSettingsView.js';
import { ServicesSettingsView } from './views/ServicesSettingsView.js';
import { CacheSettingsView } from './views/CacheSettingsView.js';
import { TasksSettingsView } from './views/TasksSettingsView.js';
import { DeploymentProfileView } from './views/DeploymentProfileView.js';
import { StorageSettingsView } from './views/StorageSettingsView.js';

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
      path: '/websites',
      name: 'settings-websites',
      component: WebSitesSettingsView,
    },
    {
      path: '/web-sites',
      name: 'settings-web-sites',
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
      path: '/server',
      name: 'settings-server',
      component: ServicesSettingsView,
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
      path: '/deployment',
      name: 'settings-deployment',
      component: DeploymentProfileView,
    },
    {
      path: '/storage',
      name: 'settings-storage',
      component: StorageSettingsView,
    },
    {
      path: '*',
      name: 'settings-fallback',
      component: GeneralSettingsView,
    },
  ],
});
