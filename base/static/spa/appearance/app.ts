// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startAppearanceApp() {
  const mountEl = document.getElementById('appearance-app');
  if (!mountEl) return;

  const app = createApp({
    template: `
      <div class="appearance-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startAppearanceApp);
} else {
  setTimeout(startAppearanceApp, 0);
}
