// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startSettingsApp() {
  const mountEl = document.getElementById('settings-app');
  if (!mountEl) return;

  const app = createApp({
    template: `
      <div class="settings-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startSettingsApp);
} else {
  setTimeout(startSettingsApp, 0);
}
