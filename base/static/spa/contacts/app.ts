// @ts-nocheck
import { createApp } from '/static/base/melodiJS/index.js';
import { router } from './router.js';
import { store } from './store.js';

function startContactsApp() {
  const mountEl = document.getElementById('contacts-app');
  if (!mountEl) return;

  // Détection des query params sur URLs directes (ex: /contacts?contact_id=... ou /contacts/view?contact_id=...)
  const urlParams = new URLSearchParams(window.location.search);
  const contactId = urlParams.get('contact_id') || urlParams.get('id');
  const currentPath = window.location.pathname || '';
  const currentHash = window.location.hash || '';

  if (contactId && (!currentHash || currentHash === '#' || currentHash === '#/')) {
    if (currentPath.includes('edit')) {
      window.location.hash = `#/edit/${encodeURIComponent(contactId)}`;
    } else {
      window.location.hash = `#/view/${encodeURIComponent(contactId)}`;
    }
  } else if ((currentPath.includes('/add') || currentPath.includes('/new')) && (!currentHash || currentHash === '#' || currentHash === '#/')) {
    window.location.hash = '#/new';
  }

  const app = createApp({
    template: `
      <div class="contacts-spa-root">
        <router-view></router-view>
      </div>
    `,
  });

  app.use(router);
  app.use(store);
  app.mount(mountEl);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', startContactsApp);
} else {
  setTimeout(startContactsApp, 0);
}
