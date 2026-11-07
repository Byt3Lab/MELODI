// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { ContactsListView } from './views/ContactsListView.js';
import { ContactFormView } from './views/ContactFormView.js';
import { ContactDetailView } from './views/ContactDetailView.js';

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    {
      path: '/',
      name: 'contacts-root',
      component: ContactsListView,
    },
    {
      path: '/list',
      name: 'contacts-list',
      component: ContactsListView,
    },
    {
      path: '/new',
      name: 'contact-new',
      component: ContactFormView,
    },
    {
      path: '/add',
      name: 'contact-add',
      component: ContactFormView,
    },
    {
      path: '/edit/:id',
      name: 'contact-edit',
      component: ContactFormView,
    },
    {
      path: '/view/:id',
      name: 'contact-view',
      component: ContactDetailView,
    },
    {
      path: '*',
      name: 'contacts-fallback',
      component: ContactsListView,
    },
  ],
});
