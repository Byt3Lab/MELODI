// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startModulesApp() {
  const mountEl = document.getElementById('modules-app');
  if (!mountEl) return;

  const app = createApp({
    template: `
      <div class="modules-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startModulesApp);
} else {
  setTimeout(startModulesApp, 0);
}
