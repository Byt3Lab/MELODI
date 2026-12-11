# Système Universel de Bug Tracking & Observabilité des Erreurs (`core/error_tracking/`)

Ce guide explique **pourquoi** MELODI embarque un sous-système universel de suivi des erreurs dans le Core et **comment** chaque module indépendant doit l'utiliser et le personnaliser via les **Actions, Filters et Events** natifs du Core.

---

## 1. Pourquoi un Système Universel dans le Core ?

En production multi-clients, laisser chaque module gérer ses erreurs avec des `print()`, des `logger.error()` ou des mécanismes ad hoc pose cinq problèmes majeurs :
1. **Angles morts en production** : un crash chez un client reste invisible tant que l'utilisateur ne fait pas une capture d'écran manuelle.
2. **Impossible d'attribuer et de prioriser** : sans normalisation (`module_slug`, `module_version`, `fingerprint`), impossible de savoir quel module plante, sur quelle version et chez combien de clients.
3. **Bruit métier vs vrais bugs** : mélanger des refus métier normaux (*« solde insuffisant »*) avec des bugs techniques noie les vrais incidents.
4. **Risques de sécurité & fuite de PII** : des logs bruts contiennent souvent des tokens, mots de passe, cookies, emails ou URLs DB.
5. **Saturation des serveurs Hub & stockage local** : remonter chaque exception en temps réel saturerait le Hub et ralentirait les requêtes clients.

### Comment MELODI résout ces 5 points par défaut
- **Zéro-effort par défaut** : le `Dispatcher` (`core/routing/dispatcher.py`) intercepte automatiquement toute exception non gérée, attribue le module fautif + sa version (`infos.json`), nettoie les secrets/PII (`scrubber.py`), calcule un `fingerprint` de déduplication et retourne un code court support (`error_id`, ex. `ERR-7F3A9C2B`) dans la réponse HTTP et le header `X-Error-Id`.
- **Stockage local dédupliqué (`base_error_events`)** : l'administrateur visualise tout le tracking sur `/admin/base/errors`, peut ignorer, supprimer ou purger (`synced`, `ignored`, `> 30j`, `all`) pour libérer l'espace de stockage.
- **Protection anti-saturation du Hub** : les rapports ne sont envoyés automatiquement vers `melodi_hub` (`POST /api/melodi_hub/v1/bugs/ingest`) qu'**une fois tous les 15 à 30 jours de façon aléatoire**, et **uniquement s'il existe au moins un bug en attente** (zéro appel réseau si aucun bug répertorié). L'administrateur peut aussi déclencher un envoi manuel depuis `/admin/base/errors`.
- **Détection automatique de régression sur le Hub** : sur `/admin/melodi_hub#/bugs`, les bugs sont regroupés multi-instances par `fingerprint` ; si une issue marquée `fixed` en `1.4.0` réapparaît sur une instance en `>= 1.4.0`, elle repasse automatiquement en statut `regressed`.
- **Extensibilité sans multi-backend** : le Core n'impose aucun registre de backends tiers ; il expose des **Actions, Filters et Events** natifs (`HookManager`) que tout module peut consommer pour personnaliser sa propre gestion d'erreurs.

---

## 2. Comment Utiliser le Bug Tracking dans un Module

### 2.1. Distinguer Erreur Métier vs Bug Technique (`MelodiError`)

Importer la hiérarchie universelle depuis `core.error_tracking` :

```python
from core.error_tracking import (
    MelodiBusinessError,
    MelodiTechnicalError,
    MelodiIntegrationError,
)
```

| Classe | `reportable` | HTTP par défaut | Quand l'utiliser |
|---|---|---|---|
| `MelodiBusinessError` | `False` | `400` | Refus métier attendu (solde insuffisant, facture déjà payée, transition d'état interdite). **Jamais capturé par le bug tracker.** |
| `MelodiTechnicalError` | `True` | `500` | Anomalie technique interne devant être suivie et corrigée. |
| `MelodiIntegrationError` | `True` | `502` | Échec d'un prestataire externe ou d'un contrat inter-module (timeout, réponse invalide). |

Toujours préfixer `code` par `<module_slug>.` :

```python
if invoice.status == "paid":
    raise MelodiBusinessError(
        "Cette facture est déjà réglée.",
        code="melodi_invoicing.invoice.already_paid",
        http_status=409,
    )
```

### 2.2. Capturer Explicitemement dans un `try/except` de Résilience

Ne jamais avaler une erreur technique silencieusement (`except Exception: pass` ou `print(e)` seul). Utiliser `app.error_tracker` **ou** l'action Core `error_tracker.capture_exception` :

```python
# Option A — Appel direct du service Core (recommandé dans les services/contrôleurs)
try:
    await pdf_engine.render(invoice_id)
except Exception as exc:
    error_id = await self.app.error_tracker.capture_exception(
        exc,
        module=self.name,
        error_code=f"{self.name}.pdf.render_failed",
        context={"invoice_id": invoice_id, "engine": "weasyprint"},
        tags={"feature": "pdf_export"},
    )

# Option B — Via l'action Core exposée dans HookManager
res = await self.execute_action("core", "error_tracker.capture_exception", {
    "exception": exc,
    "module": self.name,
    "error_code": f"{self.name}.pdf.render_failed",
    "context": {"invoice_id": invoice_id},
})
```

Pour signaler une anomalie sans exception Python :

```python
await self.app.error_tracker.capture_message(
    "Incohérence de solde détectée lors de la clôture journalière",
    module=self.name,
    severity="warning",
    error_code=f"{self.name}.closing.balance_mismatch",
    context={"journal_id": journal_id},
)
```

---

## 3. Personnaliser le Tracking via les Hooks du Core (Actions, Filters, Events)

Plutôt qu'un système multi-backend rigide, le Core expose des points d'extension natifs sur `HookManager` (namespace `"core"` et `"base"`) :

### 3.1. Catalogue des Hooks exposés

| Type | Namespace | Nom | Rôle |
|---|---|---|---|
| **Action** | `"core"` | `error_tracker.capture_exception` | Capturer une exception depuis un module |
| **Action** | `"core"` | `error_tracker.capture_message` | Capturer un message d'erreur structuré |
| **Action** | `"core"` | `error_tracker.capture_client_error` | Capturer une erreur frontend |
| **Filter** | `"core"` | `error_tracker.collect_context` | Enrichir le bloc `module_diagnostic` anonymisé avant nettoyage |
| **Filter** | `"core"` | `error_tracker.before_capture` | Modifier `severity`, `tags`, `error_code`, `context` ou annuler (`payload["skip"] = True`) |
| **Event** | `"core"` | `error_tracker.captured` | Réagir à toute erreur capturée sur l'instance |
| **Event** | `"core"` | `error_tracker.captured.<module_slug>` | Réagir uniquement aux erreurs attribuées au module `<module_slug>` |
| **Action** | `"base"` | `error_tracker.list_events` | Lister/filtrer les erreurs locales |
| **Action** | `"base"` | `error_tracker.get_status` | Consulter le statut de synchro Hub et l'espace occupé |
| **Action** | `"base"` | `error_tracker.send_now` | Déclencher l'envoi des erreurs en attente vers le Hub |
| **Action** | `"base"` | `error_tracker.purge_events` | Purger les erreurs locales (`synced`, `ignored`, `older_than`, `all`) |

### 3.2. Exemples de Personnalisation dans `module.py`

```python
class MyBusinessModule(ApplicationModule):
    async def load(self):
        # 1. Enrichir le diagnostic technique de mes erreurs
        self.add_filter("core", "error_tracker.collect_context", self._collect_error_context)

        # 2. Personnaliser la sévérité ou filtrer un bruit spécifique avant capture
        self.add_filter("core", "error_tracker.before_capture", self._before_error_capture)

        # 3. Réagir uniquement aux erreurs de MON module (ex: alerte interne, remédiation)
        self.add_event_listener(
            "core",
            f"error_tracker.captured.{self.dirname}",
            self._on_my_module_error,
        )

    async def _collect_error_context(self, payload: dict) -> dict:
        if payload.get("module_slug") == self.dirname:
            payload.setdefault("context", {})["active_provider"] = "stripe"
        return payload

    async def _before_error_capture(self, payload: dict) -> dict:
        if payload.get("module_slug") == self.dirname:
            if payload.get("error_code") == f"{self.dirname}.transient.ignore_me":
                payload["skip"] = True
            else:
                payload.setdefault("tags", {})["team"] = "billing"
        return payload

    async def _on_my_module_error(self, event_payload: dict):
        # Exemple : notifier un canal interne sur erreur critique
        if event_payload.get("severity") == "critical":
            await self.send_internal_alert(event_payload["error_id"], event_payload["message"])
```

---

## 4. Règles Non-Négociables pour Tous les Modules

1. **Zéro PII dans `context` / `tags`** : ne passer que des identifiants techniques (UUID, statuts, noms de providers), jamais d'emails, mots de passe, tokens ou données métier client. Le Core applique en plus un scrubber automatique.
2. **Version SemVer à jour dans `infos.json`** : utilisée pour l'attribution et la détection automatique de régression sur `melodi_hub`.
3. **Ne jamais réimplémenter de transport vers le Hub** : la persistance locale dédupliquée (`base_error_events`), l'UI d'administration (`/admin/base/errors`), la purge d'espace et la remontée protégée (15–30j aléatoire, ignorée si 0 bug en attente) sont entièrement gérées par `core` et `base`.
