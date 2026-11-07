import { MelodiRouter } from '/static/base/melodiJS/index.js';
import type { RouteDef } from '/static/base/melodiJS/router.js';
import { MediaLibraryView } from './views/MediaLibraryView.js';
import { MediaDetailView } from './views/MediaDetailView.js';

const routes: RouteDef[] = [
  {
    path: '/',
    component: MediaLibraryView,
  },
  {
    path: '/library',
    component: MediaLibraryView,
  },
  {
    path: '/view/:id',
    component: MediaDetailView,
  },
  {
    path: '*',
    component: MediaLibraryView,
  },
];

export const router = new MelodiRouter({
  mode: 'hash',
  routes,
});
