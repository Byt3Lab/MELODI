// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { ThemesView } from './views/ThemesView.js';
import { ThemeCustomizeView } from './views/ThemeCustomizeView.js';
import { LanguagesView } from './views/LanguagesView.js';

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    {
      path: '/',
      name: 'themes-root',
      component: ThemesView,
    },
    {
      path: '/themes',
      name: 'themes-list',
      component: ThemesView,
    },
    {
      path: '/customize',
      name: 'themes-customize',
      component: ThemeCustomizeView,
    },
    {
      path: '/languages',
      name: 'themes-languages',
      component: LanguagesView,
    },
    {
      path: '/translations',
      name: 'themes-translations-alias',
      component: LanguagesView,
    },
    {
      path: '*',
      name: 'themes-fallback',
      component: ThemesView,
    },
  ],
});
