// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { InstalledModulesView } from './views/InstalledModulesView.js';
import { ModuleDetailView } from './views/ModuleDetailView.js';
import { MarketplaceView } from './views/MarketplaceView.js';
import { UpdatesView } from './views/UpdatesView.js';
import { VendorDependenciesView } from './views/VendorDependenciesView.js';
import { VirtualFKView } from './views/VirtualFKView.js';
import { BackupsView } from './views/BackupsView.js';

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
      path: '/detail/:name',
      name: 'module-detail',
      component: ModuleDetailView,
    },
    {
      path: '/view/:name',
      name: 'module-view-alias',
      component: ModuleDetailView,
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
      path: '/relations',
      name: 'modules-relations',
      component: VirtualFKView,
    },
    {
      path: '/backups',
      name: 'modules-backups',
      component: BackupsView,
    },
    {
      path: '*',
      name: 'modules-fallback',
      component: InstalledModulesView,
    },
  ],
});
