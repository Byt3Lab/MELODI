// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { BranchesListView } from './views/BranchesListView.js';
import { BranchFormView } from './views/BranchFormView.js';
import { BranchDetailView } from './views/BranchDetailView.js';
import { BranchGeoView } from './views/BranchGeoView.js';

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    {
      path: '/',
      name: 'branches-root',
      component: BranchesListView,
    },
    {
      path: '/list',
      name: 'branches-list',
      component: BranchesListView,
    },
    {
      path: '/new',
      name: 'branch-new',
      component: BranchFormView,
    },
    {
      path: '/edit/:id',
      name: 'branch-edit',
      component: BranchFormView,
    },
    {
      path: '/view/:id',
      name: 'branch-view',
      component: BranchDetailView,
    },
    {
      path: '/geo',
      name: 'branch-geo',
      component: BranchGeoView,
    },
    {
      path: '*',
      name: 'branches-fallback',
      component: BranchesListView,
    },
  ],
});
