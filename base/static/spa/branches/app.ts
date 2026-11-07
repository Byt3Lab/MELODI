// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startBranchesApp() {
  const mountEl = document.getElementById('branches-app');
  if (!mountEl) return;

  const app = createApp({
    template: `
      <div class="branches-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startBranchesApp);
} else {
  setTimeout(startBranchesApp, 0);
}
