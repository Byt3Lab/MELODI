// @ts-nocheck
import { MelodiStore } from '/static/base/melodiJS/index.js';
import PingSever from '/static/base/utils/ping_server.js';

async function getCurrentBootInfo() {
  try {
    const res = await fetch('/api/base/ping', { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      return {
        boot_id: data && data.boot_id ? data.boot_id : null,
        boot_ts: data && typeof data.boot_ts === 'number' ? data.boot_ts : null,
      };
    }
  } catch (e) {
    // Ignore
  }
  return { boot_id: null, boot_ts: null };
}

function waitForRestartAndReload(bootInfo, message) {
  return new Promise((resolve) => {
    const Pinger = window.PingSever || PingSever;
    const pinger = new Pinger({
      desable_page: true,
      await_connexion: true,
      max_ping: 45,
      interval: 1000,
      initial_boot_id: bootInfo ? bootInfo.boot_id : null,
      initial_boot_ts: bootInfo ? bootInfo.boot_ts : null,
      message: message || 'Redémarrage de Melodi en cours, veuillez patienter...',
    });
    pinger.ping(
      () => {
        window.location.reload();
        resolve(true);
      },
      () => {
        window.location.reload();
        resolve(false);
      }
    );
  });
}

export const store = new MelodiStore({
  state: {
    modules: [],
    vendorStatus: null,
    virtualFksGraph: {
      nodes: [],
      edges: [],
      stats: {
        total_relations: 0,
        total_modules: 0,
        restrict_count: 0,
        set_null_count: 0,
        cascade_count: 0,
      },
    },
    loading: false,
    error: null,
    successMessage: null,
  },

  mutations: {
    SET_MODULES(state, data) {
      state.modules = data || [];
    },
    SET_VENDOR_STATUS(state, data) {
      state.vendorStatus = data || null;
    },
    SET_VIRTUAL_FKS_GRAPH(state, data) {
      state.virtualFksGraph = data || {
        nodes: [],
        edges: [],
        stats: {
          total_relations: 0,
          total_modules: 0,
          restrict_count: 0,
          set_null_count: 0,
          cascade_count: 0,
        },
      };
    },
    SET_LOADING(state, val) {
      state.loading = !!val;
    },
    SET_ERROR(state, err) {
      state.error = err;
    },
    SET_SUCCESS_MESSAGE(state, msg) {
      state.successMessage = msg;
    },
  },

  actions: {
    async fetchModules({ commit }) {
      commit('SET_LOADING', true);
      commit('SET_ERROR', null);
      try {
        const res = await window.melodi.api.get('/api/base/modules');
        const raw = (res && (res.modules || res.data || (res.data && res.data.modules))) || (Array.isArray(res) ? res : []);
        const list = raw.map((m) => {
          const infos = m.infos || {};
          const rawName = String(m.name || '');
          const underscoreIdx = rawName.indexOf('_');
          const hasNamespace = underscoreIdx > 0 && underscoreIdx < rawName.length - 1;
          const fallbackPublisher = hasNamespace
            ? rawName.slice(0, underscoreIdx).toLowerCase()
            : (rawName === 'base' ? 'melodi' : null);
          const fallbackShortName = hasNamespace ? rawName.slice(underscoreIdx + 1) : rawName;
          return {
            ...m,
            name: m.name,
            publisher: m.publisher !== undefined ? m.publisher : fallbackPublisher,
            short_name: m.short_name || fallbackShortName,
            is_namespaced: m.is_namespaced !== undefined ? !!m.is_namespaced : hasNamespace,
            is_active: m.is_active !== undefined ? !!m.is_active : (m.enabled === true),
            display_name: m.display_name || infos.title || infos.name || m.name,
            description: m.description !== undefined ? m.description : (infos.description || ''),
            version: m.version || infos.version || '1.0.0',
            author: m.author || infos.author || '',
            is_system: m.is_system !== undefined ? !!m.is_system : (m.name === 'base' || infos.type_distribution === 'core'),
            module_type: m.module_type || infos.module_type || (m.name === 'base' ? 'base' : 'business'),
            icon: m.icon || (infos.icon ? (infos.icon.startsWith('name=') ? `/static_base_icons?${infos.icon}` : `/static_base_icons?name=${infos.icon}`) : `/static_module_img?name=${m.name}&target=icon`),
            readiness: m.readiness || {
              is_ready: true,
              status: 'ready',
              blockers: [],
              warnings: [],
              can_auto_activate: true,
              inactive_dependencies: [],
              missing_dependencies: [],
              counts: { modules_total: 0, modules_ready: 0, python_total: 0, python_ready: 0, conflicts: 0, isolated: 0 }
            },
            module_dependencies: m.module_dependencies || (m.readiness ? m.readiness.module_dependencies : []),
            python_dependencies: m.python_dependencies || (m.readiness ? m.readiness.python_dependencies : []),
          };
        });
        commit('SET_MODULES', list);
        return list;
      } catch (e) {
        commit('SET_ERROR', e.message || 'Erreur lors du chargement des modules');
        return [];
      } finally {
        commit('SET_LOADING', false);
      }
    },

    async toggleModule({ commit }, moduleName) {
      try {
        const bootInfo = await getCurrentBootInfo();
        await window.melodi.api.get(`/api/base/on-module?mod=${encodeURIComponent(moduleName)}`);
        commit('SET_SUCCESS_MESSAGE', `Module ${moduleName} activé. Redémarrage du serveur...`);
        await waitForRestartAndReload(bootInfo, `Activation de ${moduleName}. Redémarrage de Melodi, veuillez patienter...`);
        return { success: true, message: `Module ${moduleName} activé avec succès` };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Impossible d'activer le module ${moduleName}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg, data: e.data };
      }
    },

    async activateCascade({ commit }, moduleName) {
      try {
        const bootInfo = await getCurrentBootInfo();
        const res = await window.melodi.api.post(`/api/base/modules/activate-cascade`, { mod: moduleName });
        commit('SET_SUCCESS_MESSAGE', res.message || `Module ${moduleName} et ses dépendances activés`);
        await waitForRestartAndReload(bootInfo, `Activation de ${moduleName} et ses dépendances. Redémarrage de Melodi...`);
        return { success: true, message: res.message, activated: res.activated };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec de l'activation en cascade pour ${moduleName}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg, data: e.data };
      }
    },

    async disableModule({ commit }, moduleName) {
      try {
        const bootInfo = await getCurrentBootInfo();
        await window.melodi.api.get(`/api/base/off-module?mod=${encodeURIComponent(moduleName)}`);
        commit('SET_SUCCESS_MESSAGE', `Module ${moduleName} désactivé. Redémarrage du serveur...`);
        await waitForRestartAndReload(bootInfo, `Désactivation de ${moduleName}. Redémarrage de Melodi, veuillez patienter...`);
        return { success: true, message: `Module ${moduleName} désactivé avec succès` };
      } catch (e) {
        const errMsg = e.message || `Impossible de désactiver le module ${moduleName}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async removeModule({ commit }, moduleName) {
      try {
        const bootInfo = await getCurrentBootInfo();
        await window.melodi.api.get(`/api/base/remove-module?mod=${encodeURIComponent(moduleName)}`);
        commit('SET_SUCCESS_MESSAGE', `Module ${moduleName} désinstallé. Redémarrage du serveur...`);
        await waitForRestartAndReload(bootInfo, `Désinstallation de ${moduleName}. Redémarrage de Melodi, veuillez patienter...`);
        return { success: true, message: `Module ${moduleName} désinstallé avec succès` };
      } catch (e) {
        const errMsg = e.message || `Impossible de désinstaller le module ${moduleName}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async bulkAction({ commit }, { action, modules }) {
      try {
        const bootInfo = await getCurrentBootInfo();
        const res = await window.melodi.api.post('/api/base/modules/bulk-action', {
          action,
          modules,
        });
        if (res && res.success) {
          const actionLabel = action === 'enable' ? 'Activation' : (action === 'disable' ? 'Désactivation' : 'Désinstallation');
          commit('SET_SUCCESS_MESSAGE', `${actionLabel} groupée terminée. Redémarrage du serveur...`);
          if (res.restarting !== false) {
            await waitForRestartAndReload(
              bootInfo,
              `${actionLabel} de ${modules.length} module(s). Redémarrage de Melodi, veuillez patienter...`
            );
          }
          return { success: true, ...res };
        }
        const errMsg = (res && res.error) || 'Erreur lors du traitement groupé';
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg, data: res };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || 'Erreur réseau lors de l\'action groupée';
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg, data: e.data };
      }
    },

    async fetchVendorStatus({ commit }) {
      try {
        const res = await window.melodi.api.get('/api/base/modules/vendor/status');
        const data = (res && res.data) || res || {};
        commit('SET_VENDOR_STATUS', data);
        return data;
      } catch (e) {
        commit('SET_ERROR', e.message || 'Impossible de charger le statut Vendor');
        return null;
      }
    },

    async isolatePackage({ commit, dispatch }, { moduleName, packageSpec, skipReload = false }) {
      try {
        const res = await window.melodi.api.post('/api/base/modules/vendor/isolate', {
          module_name: moduleName,
          package_spec: packageSpec,
          skip_reload: !!skipReload,
        });
        commit('SET_SUCCESS_MESSAGE', res.message || `Bibliothèque isolée pour ${moduleName}`);
        await dispatch('fetchModules');
        await dispatch('fetchVendorStatus');
        return { success: true, message: res.message, version: res.version };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec de l'isolation du paquet`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async unisolatePackage({ commit, dispatch }, { moduleName, packageName }) {
      try {
        const res = await window.melodi.api.post('/api/base/modules/vendor/unisolate', {
          module_name: moduleName,
          package_name: packageName,
        });
        commit('SET_SUCCESS_MESSAGE', res.message || `Isolation supprimée pour ${packageName}`);
        await dispatch('fetchModules');
        await dispatch('fetchVendorStatus');
        return { success: true, message: res.message };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec de la suppression de l'isolation`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async cleanOrphanPackages({ commit, dispatch }) {
      try {
        const res = await window.melodi.api.post('/api/base/modules/vendor/clean-orphans', {});
        await dispatch('fetchVendorStatus');
        return { success: true, cleaned: res.cleaned || [], count: res.count || 0 };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec du nettoyage des orphelins`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async uninstallPythonPackage({ commit, dispatch }, { packageName, force }) {
      try {
        const res = await window.melodi.api.post('/api/base/modules/vendor/uninstall', {
          package_name: packageName,
          force: !!force,
        });
        commit('SET_SUCCESS_MESSAGE', res.message || `Bibliothèque ${packageName} désinstallée`);
        await dispatch('fetchModules');
        await dispatch('fetchVendorStatus');
        return { success: true, message: res.message };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec de la désinstallation de ${packageName}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async installPythonPackage({ commit, dispatch }, { packageSpec, mode, moduleName, skipReload = false }) {
      try {
        const res = await window.melodi.api.post('/api/base/modules/vendor/install', {
          package_spec: packageSpec,
          mode: mode || 'shared',
          module_name: moduleName || null,
          skip_reload: !!skipReload,
        });
        await dispatch('fetchModules');
        await dispatch('fetchVendorStatus');
        return { success: true, message: res.message, version: res.version };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec de l'installation du paquet`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async fetchActivationPlan(_, moduleName) {
      try {
        const res = await window.melodi.api.get(`/api/base/modules/activation-plan?mod=${encodeURIComponent(moduleName)}`, {
          cache: { strategy: 'network-only' },
        });
        if (res && res.success) {
          return { success: true, data: res.data };
        }
        return { success: false, error: (res && res.error) || 'Impossible de calculer le plan d\'activation' };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || 'Impossible de calculer le plan d\'activation';
        return { success: false, error: errMsg };
      }
    },

    async installDependencyFromHub({ commit, dispatch }, { moduleSlug, downloadUrl, signatureHash }) {
      try {
        const res = await window.melodi.api.post('/api/base/hub/install-remote-module', {
          module_slug: moduleSlug || '',
          download_url: downloadUrl || '',
          signature_hash: signatureHash || '',
          allow_update: true,
          allow_upgrade: true,
          allow_backup: true,
          skip_reload: true,
        });
        if (res && res.success) {
          commit('SET_SUCCESS_MESSAGE', res.message || `Module ${moduleSlug} installé avec succès.`);
          await dispatch('fetchModules');
          return { success: true, message: res.message };
        }
        const errMsg = (res && res.error) || `Échec de l'installation de ${moduleSlug}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || `Échec de l'installation de ${moduleSlug}`;
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },

    async fetchVirtualFks({ commit }, moduleFilter = '') {
      try {
        const query = moduleFilter ? `?module=${encodeURIComponent(moduleFilter)}` : '';
        const res = await window.melodi.api.get(`/api/base/modules/virtual-fks${query}`);
        if (res && res.success) {
          commit('SET_VIRTUAL_FKS_GRAPH', {
            nodes: res.nodes || [],
            edges: res.edges || [],
            stats: res.stats || {
              total_relations: 0,
              total_modules: 0,
              restrict_count: 0,
              set_null_count: 0,
              cascade_count: 0,
            },
          });
          return { success: true, data: res };
        }
        return { success: false, error: (res && res.error) || 'Erreur lors du chargement des relations' };
      } catch (e) {
        const errMsg = (e.data && e.data.error) || e.message || 'Erreur lors du chargement des relations';
        commit('SET_ERROR', errMsg);
        return { success: false, error: errMsg };
      }
    },
  },
});
