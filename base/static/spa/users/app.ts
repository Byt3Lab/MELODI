// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startUsersApp() {
  const mountEl = document.getElementById('users-app');
  if (!mountEl) return;

  const app = createApp({
    template: `
      <div class="users-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startUsersApp);
} else {
  setTimeout(startUsersApp, 0);
}
