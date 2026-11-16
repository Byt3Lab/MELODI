// @ts-nocheck
import { MelodiRouter } from '/static/base/melodiJS/index.js';
import { UsersListView } from './views/UsersListView.js';
import { UserFormView } from './views/UserFormView.js';
import { UserDetailView } from './views/UserDetailView.js';
import { RolesListView } from './views/RolesListView.js';
import { SessionsListView } from './views/SessionsListView.js';
import { ActivityLogsView } from './views/ActivityLogsView.js';

export const router = new MelodiRouter({
  mode: 'hash',
  routes: [
    {
      path: '/',
      name: 'users-root',
      component: UsersListView,
    },
    {
      path: '/users',
      name: 'users-list',
      component: UsersListView,
    },
    {
      path: '/list',
      name: 'users-list-alias',
      component: UsersListView,
    },
    {
      path: '/detail/:id',
      name: 'user-detail',
      component: UserDetailView,
    },
    {
      path: '/view/:id',
      name: 'user-view-alias',
      component: UserDetailView,
    },
    {
      path: '/new',
      name: 'user-new',
      component: UserFormView,
    },
    {
      path: '/add',
      name: 'user-add-alias',
      component: UserFormView,
    },
    {
      path: '/edit/:id',
      name: 'user-edit',
      component: UserFormView,
    },
    {
      path: '/roles',
      name: 'roles-list',
      component: RolesListView,
    },
    {
      path: '/sessions',
      name: 'sessions-list',
      component: SessionsListView,
    },
    {
      path: '/logs',
      name: 'activity-logs',
      component: ActivityLogsView,
    },
    {
      path: '/activity-logs',
      name: 'activity-logs-alias',
      component: ActivityLogsView,
    },
    {
      path: '*',
      name: 'users-fallback',
      component: UsersListView,
    },
  ],
});
