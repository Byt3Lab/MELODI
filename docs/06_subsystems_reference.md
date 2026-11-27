# ⚡ Chapitre 6 : Sous-Systèmes d'Infrastructure

> **Objectif d'apprentissage :** Comprendre et exploiter les 4 grands sous-systèmes techniques du Core : les tâches d'arrière-plan asynchrones (`tasks`), le service de courriels multi-fournisseurs (`mail`), la couche d'abstraction de fichiers hybride (`file_management`) et le courtier temps réel WebSockets (`websocket`).

---

## 1. Gestionnaire de Tâches Asynchrones (`core/tasks/`)

Certains traitements métiers sont trop longs pour être exécutés pendant la durée de vie d'une requête HTTP (génération d'un grand livre comptable de 10 000 pages, import massif d'un fichier CSV de 50 000 articles, recalcul global des stocks).

Si vous exécutez ces opérations dans un contrôleur web, le navigateur de l'utilisateur tournera dans le vide et déclenchera un timeout.

```mermaid
sequenceDiagram
    participant User as Utilisateur Web
    participant Ctrl as Contrôleur Web
    participant TM as TaskManager (Core)
    participant Worker as Worker Asynchrone

    User->>Ctrl: POST /api/fleet/import-csv (Fichier lourd)
    Ctrl->>TM: run_task(process_csv, file_path)
    TM-->>Ctrl: Retourne task_id = "task_8941" instantanément
    Ctrl-->>User: 202 Accepted {task_id: "task_8941", status: "running"}
    
    TM->>Worker: Exécute process_csv() en arrière-plan
    Worker->>Worker: Traitement ligne par ligne...
    Worker-->>TM: Tâche terminée (Success)
    
    User->>Ctrl: GET /api/fleet/import-status?id=task_8941
    Ctrl->>TM: get_status("task_8941")
    TM-->>Ctrl: {status: "completed", progress: 100}
    Ctrl-->>User: {status: "completed"}
```

### 1.1 Lancer une tâche en arrière-plan
Dans [core/tasks/task_manager.py](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/tasks/task_manager.py), `TaskManager` fournit une interface unifiée :

```python
async def importer_vehicules_lourd(file_path: str):
    # Logique de traitement lourd
    pass

# Dans un contrôleur :
task_id = await request.app.task_manager.run_task(
    importer_vehicules_lourd, 
    file_path="/storage/uploads/vehicles.csv"
)

return response.json({
    "success": True, 
    "message": "Import démarré en arrière-plan",
    "task_id": task_id
})
```

---

## 2. Le Service de Courriels Multi-Fournisseurs (`core/mail/`)

MELODI intègre un moteur de messagerie complet capable de basculer dynamiquement entre plusieurs fournisseurs sans modifier une seule ligne de code métier :

```mermaid
graph TD
    Service["MailService (core/mail/service.py)"]
    
    Service --> SMTP["SMTPProvider (Serveur local ou d'entreprise)"]
    Service --> SES["SESProvider (Amazon Simple Email Service)"]
    Service --> Postfix["PostfixProvider (Service Linux système)"]
    Service --> Custom["CustomModuleProvider (Fournisseur tiers)"]
```

### 2.1 Construction et Envoi d'un Message
Pour envoyer un email transactionnel (ex: confirmation d'assignation de véhicule avec contrat PDF) :

```python
from core.mail import Message, Attachment

# 1. Préparation de la pièce jointe
piece_jointe = Attachment.from_path(
    path="/storage/documents/contrat.pdf",
    filename="Contrat_Vehicule.pdf"
)

# 2. Composition du message
message = Message(
    to=["chauffeur@entreprise.com"],
    subject="Votre nouveau véhicule d'entreprise",
    body="Bonjour, veuillez trouver ci-joint votre contrat d'assignation.",
    html="<h1>Félicitations</h1><p>Veuillez trouver ci-joint votre contrat.</p>",
    attachments=[piece_jointe]
)

# 3. Expédition asynchrone via le service actif
await request.app.mail_service.send_message(message)
```

---

## 3. Stockage de Fichiers Hybride (`core/file_management/`)

Pour gérer les documents d'entreprise, factures et photos, MELODI abstrait le support de stockage physique derrière l'interface [StorageInterface](file:///home/gomsugaetant/Documents/byt3lab/projets/MELODI/core/file_management/storage_interface.py).

```mermaid
classDiagram
    class StorageInterface {
        <<interface>>
        +upload(file, path)
        +get_url(path)
        +delete(path)
        +exists(path)
    }
    class LocalStorage {
        +upload()
    }
    class AwsS3Storage {
        +upload()
    }
    class GcStorage {
        +upload()
    }
    StorageInterface <|.. LocalStorage
    StorageInterface <|.. AwsS3Storage
    StorageInterface <|.. GcStorage
```

### 3.1 Utilisation transparente dans un module
Le développeur ne se soucie pas de savoir si le client déploie sur un serveur dédié ou sur le Cloud AWS :

```python
# Téléversement d'un fichier reçu par requête HTTP
file_content = await request.files["carte_grise"].read()
storage_path = f"fleet/registration/{vehicle_id}.pdf"

# Écriture transparente (sur disque ou sur S3 selon la config active)
await request.app.storage.upload(file_content, storage_path)

# Obtention de l'URL d'accès sécurisée
public_url = request.app.storage.get_url(storage_path)
```

---

## 4. WebSockets & Process Management Découplés (`modules/melodi_ws` & `modules/melodi_pm`)

Afin de préserver le minimalisme absolu du `core/`, les fonctionnalités temps réel et de supervision de processus sont prises en charge par des modules spécialisés :

### 4.1 Service WebSockets (`modules/melodi_ws/`)
Le module `melodi_ws` fournit un service temps réel asynchrone (`WebSocketService`) :
- Gestion des connexions clients WebSocket sécurisées.
- Canaux de diffusion (`broadcast`) et messages ciblés (`send_to`).
- API REST et interface d'administration SPA pour inspecter les canaux actifs.

```python
# Exemple de diffusion via le service de websocket
ws_service = request.app.module_manager.get_module("melodi_ws").ws_service
await ws_service.broadcast(
    channel="fleet_live_dashboard",
    data={
        "event": "vehicle_status_changed",
        "plate": "AB-123-CD",
        "new_status": "maintenance"
    }
)
```

### 4.2 Superviseur de Processus (`modules/melodi_pm/`)
Le module `melodi_pm` supervise les processus applicatifs et workers système (démarrage, arrêt, monitoring CPU/RAM, redémarrage automatique) sans alourdir le noyau.

---

## 🧭 Prochaine Étape

Vous maîtrisez à présent tous les sous-systèmes d'ingénierie du framework. Consultez le dictionnaire technique complet de l'ensemble des classes et fonctions du Core :  
👉 **[Chapitre 7 : Référence Complète de l'API Core](07_core_api_reference.md)**
