import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startMediaApp(): void {
  const mountEl = document.getElementById('media-app');
  if (!mountEl) return;

  const app = createApp({
    template: `
      <div class="media-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startMediaApp);
} else {
  setTimeout(startMediaApp, 0);
}
