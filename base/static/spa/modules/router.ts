// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { InstalledModulesView } from './views/InstalledModulesView.js';
import { MarketplaceView } from './views/MarketplaceView.js';
import { UpdatesView } from './views/UpdatesView.js';
import { VendorDependenciesView } from './views/VendorDependenciesView.js';

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    {
      path: '/',
      name: 'modules-root',
      component: InstalledModulesView,
    },
    {
      path: '/list',
      name: 'modules-list',
      component: InstalledModulesView,
    },
    {
      path: '/install',
      name: 'modules-install',
      component: MarketplaceView,
    },
    {
      path: '/marketplace',
      name: 'modules-marketplace-alias',
      component: MarketplaceView,
    },
    {
      path: '/add',
      name: 'modules-add-alias',
      component: MarketplaceView,
    },
    {
      path: '/updates',
      name: 'modules-updates',
      component: UpdatesView,
    },
    {
      path: '/vendor',
      name: 'modules-vendor',
      component: VendorDependenciesView,
    },
    {
      path: '/dependencies',
      name: 'modules-dependencies-alias',
      component: VendorDependenciesView,
    },
    {
      path: '*',
      name: 'modules-fallback',
      component: InstalledModulesView,
    },
  ],
});
