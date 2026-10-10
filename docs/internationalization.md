# Guide Technique — Internationalisation (i18n) et Système de Langues dans MELODI ERP

Ce guide détaille l'architecture du système de langues et d'internationalisation (i18n) de **MELODI ERP**.
Il est destiné aux développeurs et créateurs de modules pour concevoir des fonctionnalités multilingues sans complexité.

---

## 1. Principes Fondamentaux

Dans MELODI, l'internationalisation n'est pas une surcouche optionnelle : elle fait partie du socle applicatif (`core/utils/translation.py`, `core/routing/response.py`, `core/module/module.py`).

1. **Architecture Décentralisée par Module** : Chaque module possède ses propres fichiers de traduction dans son dossier `langs/`. Il n'y a pas de fichier géant centralisé difficile à fusionner lors des mises à jour.
2. **Support Bilingue Obligatoire** : Tout module officiel ou tiers doit fournir au minimum les traductions en **Français (`fr`)** et en **Anglais (`en`)**.
3. **Résolution Dynamique & Cascade Intelligente** : Si un terme n'est pas traduit dans le fichier ciblé, le moteur cherche successivement dans `messages.json`, puis dans les autres fichiers du module, puis dans le module `base` (dictionnaire système global), avant d'utiliser la valeur par défaut ou la clé elle-même.
4. **Zéro Erreur au Runtime** : Une clé manquante ne provoque jamais de plantage de template Jinja2. Elle affiche gracieusement la clé ou le libellé de repli fourni.
5. **Persistance Transparente** : La préférence de langue est mémorisée dans la session utilisateur (`session['lang']`) et appliquée à toutes les pages visitées.

---

## 2. Structure d'un Pack de Langue de Module

Pour chaque module, créez l'arborescence suivante :

```text
modules/mon_module/langs/
├── fr/
│   ├── infos.json
│   ├── messages.json
│   └── contacts.json (optionnel, pour découpage thématique)
└── en/
    ├── infos.json
    ├── messages.json
    └── contacts.json (optionnel)
```

### 2.1 Métadonnées du pack (`infos.json`)
Ce fichier permet au gestionnaire de langues de MELODI de découvrir le pack, de vérifier sa compatibilité et d'afficher le drapeau correspondant dans le sélecteur d'interface.

```json
{
  "code": "fr",
  "name": "Français",
  "native_name": "Français",
  "flag": "🇫🇷",
  "version": "1.0.0",
  "module": "mon_module",
  "min_module_version": "0.1.0",
  "max_module_version": "99.0.0",
  "description": "Pack de langue française pour Mon Module",
  "author": "BYT3LAB"
}
```

Pour la version anglaise (`en/infos.json`) :
```json
{
  "code": "en",
  "name": "English",
  "native_name": "English",
  "flag": "🇬🇧",
  "version": "1.0.0",
  "module": "mon_module",
  "min_module_version": "0.1.0",
  "max_module_version": "99.0.0",
  "description": "English language pack for My Module",
  "author": "BYT3LAB"
}
```

### 2.2 Dictionnaire de traduction (`messages.json`)
C'est le fichier de dictionnaire principal. Il contient un objet JSON simple avec les associations clé-valeur :

**`langs/fr/messages.json`** :
```json
{
  "dashboard_title": "Tableau de Bord Commercial",
  "welcome_msg": "Bienvenue sur votre espace de gestion.",
  "add_client": "Ajouter un client",
  "save_btn": "Enregistrer les modifications",
  "client_created_success": "Le client a été créé avec succès."
}
```

**`langs/en/messages.json`** :
```json
{
  "dashboard_title": "Commercial Dashboard",
  "welcome_msg": "Welcome to your management portal.",
  "add_client": "Add a client",
  "save_btn": "Save changes",
  "client_created_success": "Client successfully created."
}
```

---

## 3. Utilisation dans les Templates HTML (Jinja2)

Le moteur de rendu `response.render_page(page)` injecte automatiquement les fonctions d'assistance `t()` et `_()` dans le contexte Jinja2.

#### 3.1 Utilisation basique
```html
<h1 class="ds-page-header-title">{{ t('dashboard_title') }}</h1>
<p class="ds-text-muted">{{ _('welcome_msg') }}</p>

<!-- Avec une valeur par défaut en cas d'absence de la clé -->
<button class="ds-btn ds-btn-primary">
    {{ t('save_btn', 'Enregistrer') }}
</button>
```

### 3.2 Avec variables de contexte dynamiques `[variable]`
Le système supporte un dictionnaire `context` pour injecter des valeurs dynamiques et respecter les structures grammaticales propres à chaque langue :
```html
<!-- Dictionnaire context passé en argument -->
<p>{{ t('welcome_user', context={'username': current_user.name, 'count': unread_count}) }}</p>

<!-- Avec valeur de repli personnalisée contenant aussi des variables -->
<span class="ds-badge ds-badge-info">
    {{ t('order_status', default='Commande [order_id] pour [customer]', context={'order_id': order.id, 'customer': order.client_name}) }}
</span>
```

### 3.3 Ciblage d'un fichier JSON spécifique
Si vous organisez vos traductions dans des fichiers séparés (ex: `contacts.json`) :
```html
<span>{{ t('email_label', filename='contacts') }}</span>
```

### 3.4 Traduction de chaînes issues d'un autre module
Si votre template a besoin d'un terme appartenant au module de base ou à un autre module :
```html
<span>{{ t('logout', module='base') }}</span>
```

---

## 4. Utilisation dans le Backend Python (Contrôleurs et Services)

### 4.1 Dans un contrôleur ou une méthode de module
Chaque classe dérivant de `Module` ou `ApplicationModule` dispose des méthodes `.t()` et `.translate()`.
Vous pouvez passer un dictionnaire `context` contenant vos variables :

```python
class ClientWebController:

    @staticmethod
    async def create_client(request, response):
        # 1. Traduction simple
        success_msg = response.module.t(
            "client_created_success", 
            default="Client créé avec succès."
        )

        # 2. Traduction dynamique avec dictionnaire context
        notification_msg = response.module.t(
            "client_assigned_notification",
            default="Le client [client_name] a été assigné à l'agence [branch_name].",
            context={
                "client_name": client.name,
                "branch_name": branch.name
            }
        )

        # 3. Forcer une langue cible spécifique (ex: pour l'envoi d'un email en anglais)
        en_invoice_msg = response.module.t(
            "invoice_dispatched",
            lang="en",
            context={
                "invoice_number": "INV-2026-0042",
                "recipient": client.name
            }
        )
        
        return response.json({
            "status": "ok", 
            "message": success_msg,
            "notification": notification_msg,
            "en_summary": en_invoice_msg
        })
```

### 4.2 Helper global (`t` et `_`)
Dans les services isolés, modèles ou tâches de fond :
```python
from core.utils.translation import t, _

# Utilise le dictionnaire système base avec variables de contexte
label = t("system_error", default="Erreur survenue sur le service [service_name]", context={"service_name": "SMTP"})

# Exemple avec variation de disposition grammaticale entre langues
# FR: "La commande [order_id] a été expédiée à [customer]."
# EN: "To [customer], order [order_id] was successfully dispatched."
order_label_fr = t("demo.order_status", lang="fr", context={"order_id": "CMD-104", "customer": "Acme SAS"})
order_label_en = t("demo.order_status", lang="en", context={"order_id": "CMD-104", "customer": "Acme SAS"})
```

---

## 5. Gestion des Variables de Contexte et Syntaxe `[variable]`

### 5.1 Pourquoi des crochets `[variable]` et un dictionnaire `context` ?
Dans un ERP international, la position des mots et la syntaxe varient profondément entre les langues :
- **En français** : le complément ou la destination se place généralement après le verbe.
- **En anglais ou en allemand** : la destination ou le sujet peut se trouver en tête de phrase pour accentuer le contexte.
- **Concaténer des chaînes en dur** (`"Bienvenue " + user + ", vous avez " + count + " tâches."`) produit des phrases incorrectes ou incompréhensibles dans d'autres langues.

En utilisant la syntaxe à crochets `[variable]`, chaque langue positionne librement les éléments selon ses règles grammaticales :

#### Exemple dans les dictionnaires JSON :

**`langs/fr/messages.json`** :
```json
{
  "welcome_banner": "Bienvenue [username], vous avez [count] tâches en attente.",
  "shipping_notice": "La commande [order_id] a été expédiée à [customer]."
}
```

**`langs/en/messages.json`** :
```json
{
  "welcome_banner": "Welcome [username], [count] tasks are waiting for you.",
  "shipping_notice": "To [customer], order [order_id] was successfully dispatched."
}
```

#### Exécution en Python :
```python
context = {"username": "Alice", "count": 5}

# En Français :
t("welcome_banner", lang="fr", context=context)
# => "Bienvenue Alice, vous avez 5 tâches en attente."

# En Anglais :
t("welcome_banner", lang="en", context=context)
# => "Welcome Alice, 5 tasks are waiting for you."
```

### 5.2 Robustesse et Tolérance aux variables manquantes
Si une variable n'est pas fournie dans le dictionnaire `context`, le moteur de traduction conserve la balise brute `[variable]` sans lever d'exception (`KeyError`) et sans interrompre l'affichage de l'application :

```python
# Contexte partiel :
t("welcome_banner", context={"username": "Bob"})
# => "Bienvenue Bob, vous avez [count] tâches en attente."
```

---

## 6. Mécanisme de Changement de Langue

L'ERP fournit une route dédiée pour basculer la langue utilisateur :

```text
GET /set-language?lang=<code>&redirect=<url_de_retour>
```

Exemple d'URL :
```text
/set-language?lang=en&redirect=/admin/base/users
```

Fonctionnement :
1. La route valide le code langue demandé contre les packs installés.
2. Elle écrit la nouvelle langue dans `session['lang']`.
3. Elle redirige l'utilisateur vers l'URL fournie (ou vers `/admin` par défaut).
4. Le sélecteur de langue dans l'en-tête admin (`layout_admin_header.html`) affiche la langue active et permet de basculer en un clic.

---

## 7. Bonnes Pratiques & Règles pour les Développeurs

1. **Ne concaténez jamais de morceaux de phrases** : N'écrivez jamais `"Bonjour " + user` ou `t('bonjour') + " " + user`. Utilisez toujours `t('bonjour_user', context={'user': user})`.
2. **Utilisez la syntaxe `[nom_variable]` dans les dictionnaires** : Utilisez des noms explicites en minuscules (`[username]`, `[order_id]`, `[amount]`, `[date]`).
3. **Passez un dictionnaire unique `context={...}`** : Ne multipliez pas les arguments disparates ; regroupez les données dynamiques dans le paramètre `context`.
4. **Fournissez toujours une valeur par défaut contextualisée** : `t('cle', default='Bonjour [user]', context={'user': u})`.
5. **Vérifiez la présence des deux dossiers `fr` et `en`** avec des fichiers `infos.json` valides avant de valider votre module.
