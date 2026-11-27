# Guide Officiel — Framework Frontend Réactif MelodiJS

Ce guide constitue la référence officielle du micro-framework frontend **MelodiJS** (`base/static/melodiJS/`), standard adopté par **MELODI ERP** pour l'ensemble des interfaces réactives, tableaux de bord interactifs, terminaux de caisse (POS/KDS) et applications web progressives (PWA).

---

## 1. Pourquoi MelodiJS dans MELODI ERP ?

Dans un ERP modulaire et hot-pluggable :
1. **Zéro étape de build (No Bundler)** : Les modules métiers sont activables et désactivables à chaud sans nécessiter de compilation Webpack, Vite ou Node.js sur le serveur de production.
2. **Options API familière (type Vue.js)** : La structure déclarative (`data`, `computed`, `methods`, `watch`, `hooks`) permet aux développeurs et aux intelligences artificielles (LLM) de coder des composants propres, structurés et sans hallucinations.
3. **Élimination du "DOM Spaghetti" de Vanilla JS** : Plus de manipulation manuelle verbeuse et fragile (`document.querySelector`, `innerHTML`, `appendChild`, gestion désordonnée des écouteurs).
4. **Réactivité fine (Fine-grained Reactivity)** : Moteur de signaux (`SignalRead`, `SignalWrite`) et d'effets (`createEffect`) exécutant les mises à jour chirurgicales du DOM sans recalculer l'arbre complet (Virtual DOM superflu).
5. **Complémentarité parfaite avec Jinja2** : Jinja2 produit le squelette HTML5 et injecte les traductions multilingues (`{{ t(...) }}`) côté serveur en quelques millisecondes, tandis que MelodiJS prend le relais côté client pour l'interactivité dynamique.

---

## 2. Architecture & Modules de MelodiJS

L'écosystème MelodiJS se compose de trois modules ES natifs situés dans `base/static/melodiJS/` :

```text
base/static/melodiJS/
├── melodijs.js      # Moteur réactif central, Options API, directives et composants
├── router.js        # MelodiRouter : Micro-routage SPA (mode hash) & navigation
└── store.js         # MelodiStore : Gestionnaire d'état partagé réactif
```

---

## 3. Règle Fondamentale : Isolation des Délimiteurs (`[['[[', ']]']]`) & Helper `index.js`

Pour éviter tout conflit entre le moteur de templates Jinja2 (`{{ expression }}`) et les interpolations réactives du client, **toutes les interpolations MelodiJS utilisent les délimiteurs alternatifs `[['[[', ']]']]`**.

### Le Helper Simplifié : `base/static/melodiJS/index.js`
Pour simplifier le code et éviter d'avoir à spécifier `delimiters: ['[[', ']]']` manuellement dans chaque fichier, importez directement depuis `/static/base/melodiJS/index.js` :

```javascript
// Les délimiteurs ['[[', ']]'] sont configurés automatiquement par défaut !
import { createApp, MelodiRouter, MelodiStore } from '/static/base/melodiJS/index.js';

const app = createApp({
  data() {
    return {
      message: 'Bienvenue dans MELODI'
    };
  }
});

app.mount('#mon-app');
```

Dans le template HTML / Jinja2 :
```html
<div id="mon-app">
  <!-- Rendu serveur Jinja2 i18n -->
  <h3>{{ t('orders.title', 'Liste des Commandes') }}</h3>

  <!-- Rendu client réactif MelodiJS (sans conflit avec Jinja2) -->
  <p>[[ message ]]</p>
</div>
```

Le fichier `index.js` exporte également le helper `defineComponent(def)` qui injecte automatiquement les délimiteurs sur les sous-composants.

---

## 4. Directives et Fonctionnalités du Template

MelodiJS prend en charge un ensemble complet de directives réactives :

| Directive | Description & Syntaxe | Exemple |
| :--- | :--- | :--- |
| **Interpolation** | Affichage de texte réactif | `[[ user.name ]]` ou `[[ formatPrice(total) ]]` |
| `v-if` / `v-else-if` / `v-else` | Rendu conditionnel avec gestion des commentaires | `<div v-if="loading">...</div><div v-else>...</div>` |
| `v-show` | Bascule d'affichage CSS (`display: none`) | `<div v-show="isVisible">Panneau</div>` |
| `v-for` | Rendu de liste itérative | `<li v-for="item in items">[[ item.title ]]</li>` |
| `v-model` | Liaison bidirectionnelle (input, textarea, select, checkbox) | `<input v-model="searchQuery" type="text">` |
| `:attribut` ou `v-bind:` | Liaison réactive d'attributs HTML ou classes | `:class="{'active': isActive}"`, `:disabled="isSubmitting"` |
| `@event` ou `v-on:` | Écouteurs d'événements avec modificateurs | `@click="save"`, `@click.stop="toggle"`, `@submit.prevent="submit"` |

### Modificateurs d'Événements Natifs
- **`.stop`** : Appelle automatiquement `event.stopPropagation()` pour stopper la propagation vers les conteneurs parents.
- **`.prevent`** : Appelle automatiquement `event.preventDefault()` (idéal pour les formulaires ou liens).
- **Combinaison** : `@click.stop.prevent="action"` cumule les deux comportements.

---

## 5. Anatomie d'un Composant Réactif

```javascript
import { createApp } from '/static/base/melodiJS/melodijs.js';

const MyComponent = {
  delimiters: ['[[', ']]'],
  template: `
    <div class="ds-card p-3">
      <div class="d-flex justify-content-between align-items-center mb-2">
        <h5 class="mb-0">[[ title ]]</h5>
        <span class="ds-badge ds-badge-primary">[[ cartCount ]] article(s)</span>
      </div>

      <div v-if="loading" class="ds-skeleton-card" style="height: 120px;"></div>

      <div v-else class="row g-2">
        <div v-for="item in filteredItems" class="col-12 col-md-6">
          <div class="ds-card p-2 d-flex justify-content-between align-items-center">
            <span>[[ item.name ]] — <strong>[[ item.price ]] XAF</strong></span>
            <button type="button" class="ds-btn ds-btn-sm ds-btn-outline" @click.stop="addToCart(item)">
              + Ajouter
            </button>
          </div>
        </div>
      </div>
    </div>
  `,
  data() {
    return {
      title: 'Catalogue Produits',
      items: [],
      cart: [],
      loading: true,
      search: ''
    };
  },
  computed: {
    cartCount() {
      return this.cart.reduce((sum, i) => sum + i.quantity, 0);
    },
    filteredItems() {
      if (!this.search.trim()) return this.items;
      return this.items.filter(i => i.name.toLowerCase().includes(this.search.toLowerCase()));
    }
  },
  watch: {
    cart: {
      handler(newCart) {
        console.log('[MelodiJS] Panier mis à jour:', newCart.length);
      },
      deep: true
    }
  },
  hooks: {
    async mounted() {
      await this.loadCatalog();
    }
  },
  methods: {
    async loadCatalog() {
      this.loading = true;
      try {
        const res = await melodi.api.get('/api/mon_module/catalog', {
          cache: { strategy: 'stale-while-revalidate', ttl: 60000 }
        });
        if (res && res.data) {
          this.items = res.data;
        }
      } catch (err) {
        console.error('Erreur chargement catalogue:', err);
      } finally {
        this.loading = false;
      }
    },
    addToCart(item) {
      const found = this.cart.find(c => c.id === item.id);
      if (found) {
        found.quantity += 1;
      } else {
        this.cart.push({ ...item, quantity: 1 });
      }
    }
  }
};
```

---

## 6. Micro-Routage SPA avec `MelodiRouter`

Pour les interfaces nécessitant des sous-vues sans rechargement de page (Terminaux POS, applications PWA mobiles, tunnels de commande) :

```javascript
import { createApp } from '/static/base/melodiJS/melodijs.js';
import { MelodiRouter } from '/static/base/melodiJS/router.js';

const router = new MelodiRouter({
  mode: 'hash', // Mode obligatoire pour les SPAs intégrées à l'ERP
  progress: {
    enabled: true,       // Activé nativement par défaut
    color: '#0d6efd',    // Personnalisable aux couleurs du thème MELODI
    height: '2.5px',
    showSpinner: false
  },
  scrollBehavior: 'top', // Défilement fluide synchronisé après montage DOM ('top' | false | fn)
  routes: [
    { path: '/', component: TablesView },
    { path: '/tables', component: TablesView },
    { path: '/catalog', component: () => import('./views/CatalogView.js') }, // Support async natif
    { path: '/cart', component: CartView },
    { path: '/order/:orderId', component: OrderDetailView }
  ]
});

// Guard de navigation optionnel (synchrone ou asynchrone)
router.beforeEach(async (to, from, next) => {
  console.log(`[Router] Navigation de ${from} vers ${to}`);
  next();
});

// Événements de cycle de vie de navigation (navigation:start, navigation:complete, navigation:cancelled, navigation:error)
router.on('navigation:complete', ({ to, from, navigationId }) => {
  console.log(`[Router] Navigation #${navigationId} terminée vers ${to}`);
});

const app = createApp({
  delimiters: ['[[', ']]'],
  store: {
    cart: [],
    activeTable: null
  }
});

app.use(router);
await app.mount('#pwa-app-root');
```

Dans le template HTML :
```html
<div id="pwa-app-root">
  <!-- Affichage dynamique de la vue active -->
  <router-view></router-view>
</div>
```

---

## 7. Gestion de l'État Global avec `MelodiStore`

Le store réactif permet de partager des données entre plusieurs composants isolés :

```javascript
import { MelodiStore } from '/static/base/melodiJS/store.js';

const store = new MelodiStore({
  state: {
    userSession: null,
    unreadNotifications: 3,
    activeTerminalId: 'POS-01'
  },
  mutations: {
    decrementNotifications(state) {
      if (state.unreadNotifications > 0) state.unreadNotifications--;
    }
  }
});
```

Chaque composant accède automatiquement à l'état via `this.$store`.

---

## 8. Intégration avec `core/page_builder` et le Design System

Les composants MelodiJS s'intègrent nativement avec le moteur de composition Python de MELODI ([`core/page_builder`](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/page_builder)) :

```python
from core.page_builder import Component

def ReactivePOSComponent(branch_id: str) -> Component:
    comp = Component(
        module_name="mon_module",
        name="pos_shell",
        context={"branch_id": branch_id}
    )
    # Déclaration des scripts - AssetManager déduplique automatiquement
    comp.require_js("/static/base/utils/api.js", priority=10)
    comp.require_js("/static/base/melodiJS/melodijs.js", priority=15, type="module")
    comp.require_js("/static/base/melodiJS/router.js", priority=16, type="module")
    comp.require_js("/static/mon_module/js/pos_app.js", priority=25, type="module")
    return comp
```

Dans le template Jinja2 (`templates/pos_shell.html`) :
```html
<div id="pos-terminal-root" class="pos-container" data-branch-id="{{ branch_id }}">
  <header class="d-flex justify-content-between align-items-center mb-3">
    <h4 class="ds-title">{{ t('pos.terminal_title', 'Point de Vente Express') }}</h4>
    <span class="ds-badge ds-badge-success">[[ terminalStatus ]]</span>
  </header>

  <router-view></router-view>
</div>
```

---

## 9. Bonnes Pratiques et Anti-Patterns

### ✅ À faire
1. **Toujours configurer `delimiters: ['[[', ']]']`** sur chaque application ou composant racine.
2. **Utiliser systématiquement `melodi.api`** (`melodi.api.get`, `post`, `patch`, `delete`) pour toutes les requêtes réseau afin de bénéficier du cache SWR, de l'invalidation par tags et de la déduplication.
3. **Afficher des squelettes de chargement** (`.ds-skeleton-*`) dès que `loading: true`.
4. **Découper les interfaces complexes en sous-composants ou routes micro-SPA** via `MelodiRouter`.

### ❌ À proscrire
1. **Écrire du code Vanilla JS impératif verbeux** (chaînes infinies de `querySelector`, `innerHTML += ...`, ou écouteurs d'événements créés manuellement sans nettoyage).
2. **Importer des frameworks externes lourds** (React, bundle complet Vue.js, Angular) : MelodiJS est le standard natif 0-build du projet.
3. **Effectuer des requêtes SQL dans les contrôleurs Web pour les injecter dans Jinja2** : Jinja2 produit uniquement la coquille d'accueil et l'i18n, MelodiJS hydrate les données via l'API REST.
4. **Laisser des écrans vides pendant les requêtes réseau** sans utiliser les Skeleton Loaders.
