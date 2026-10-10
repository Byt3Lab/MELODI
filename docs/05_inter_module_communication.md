# 🔗 Chapitre 5 : Communication Inter-Modules & Découplage

> **Objectif d'apprentissage :** Maîtriser le principe fondamental d'architecture de MELODI ERP : comment deux modules indépendants peuvent collaborer, échanger des données et maintenir l'intégrité de l'entreprise **sans jamais créer de dépendances physiques SQL (`FOREIGN KEY`)** et sans couplage de code direct.

---

## 1. Le Piège des ERP Monolithiques : "L'Effet Papillon"

Dans un ERP mal conçu, les modules sont fortement couplés au niveau SQL :

```sql
-- DANS UN MAUVAIS DESIGN (À PROSCRIRE) :
ALTER TABLE fleet_vehicles 
ADD CONSTRAINT fk_vehicle_driver 
FOREIGN KEY (driver_id) REFERENCES base_contacts(id);
```

### Pourquoi cette contrainte physique est désastreuse ?
1. **Verrouillage des désinstallations** : Si un administrateur veut désinstaller ou mettre à jour le module `fleet`, PostgreSQL refuse de manipuler les tables car d'autres contraintes bloquent les clés.
2. **Crash en cascade lors des suppressions** : Si un utilisateur supprime un contact dans `base`, soit PostgreSQL lève une exception violente `ForeignKeyViolation`, soit un `CASCADE DELETE` supprime silencieusement des véhicules de l'entreprise !
3. **Impossibilité de découper en micro-bases** : Si demain votre entreprise décide de migrer la gestion de flotte sur une base analytique distincte, le schéma SQL est brisé.

---

## 2. La Règle Fondamentale de MELODI

> **Une clé étrangère physique (`FOREIGN KEY`) n'est JAMAIS requise pour relier deux données.**  
> Une jointure SQL (`JOIN`) fonctionne parfaitement sur de simples colonnes de même type, sans aucune contrainte PostgreSQL.

```mermaid
graph TD
    subgraph Module Base
        Contact["base_contacts<br/><b>id</b> (Integer)"]
    end

    subgraph Module Fleet
        Vehicle["fleet_vehicles<br/><b>driver_id</b> (Integer)"]
    end

    Contact -.->|"Lien logique (ID pur)<br/>PAS DE CONTRAINTE SQL"| Vehicle
```

### Démonstration : La jointure SQL reste 100% valide
```sql
SELECT 
    v.license_plate, 
    v.brand, 
    c.name AS driver_name, 
    c.phone AS driver_phone
FROM fleet_vehicles AS v
LEFT JOIN base_contacts AS c 
    ON v.driver_id = c.id;
```
Cette requête s'exécute à la vitesse maximale de PostgreSQL (notamment en posant un index `CREATE INDEX idx_fleet_driver ON fleet_vehicles(driver_id)`), sans imposer de contrainte de verrouillage physique.

---

## 3. Le Cycle des Hooks : Gérer la Suppression sans Couplage

Puisqu'il n'y a pas de `FOREIGN KEY` physique, comment garantir l'intégrité métier ? Par exemple :  
*Comment empêcher la suppression d'un chauffeur s'il conduit un véhicule actif ?*

Dans MELODI, **le module propriétaire de la donnée émet des hooks de cycle de vie**, et les autres modules s'y abonnent librement.

```mermaid
sequenceDiagram
    participant User as Gestionnaire RH
    participant Base as Module Base (Contact)
    participant Hook as HookManager (Core)
    participant Fleet as Module Fleet (Véhicules)

    User->>Base: Supprimer Contact ID #42
    Base->>Hook: trigger("base.contact.before_delete", contact_id=42)
    Hook->>Fleet: Exécute l'écouteur abonné
    Fleet->>Fleet: SELECT COUNT(*) FROM fleet_vehicles WHERE driver_id = 42
    
    alt Le chauffeur a un véhicule actif
        Fleet-->>Hook: Lève une exception "Impossible : véhicule assigné !"
        Hook-->>Base: Interrompt la suppression
        Base-->>User: Erreur 400 : Ce contact est assigné à un véhicule.
    else Aucun véhicule assigné
        Fleet-->>Hook: Validation OK
        Base->>Base: Supprime le contact en base
        Base->>Hook: trigger("base.contact.after_delete", contact_id=42)
        Hook->>Fleet: Nettoie les caches ou journaux
        Base-->>User: Succès : Contact supprimé.
    end
```

---

## 4. Implémentation Concrète dans le Code

### 4.1 Dans le Module Propriétaire (`base`)
Lors de la suppression d'un contact, le module `base` prévient le système :

```python
# Dans BaseContactService.delete_contact(contact_id):
# 1. Hook pré-suppression (permet aux modules tiers d'annuler)
await self.app.hook_manager.trigger("base.contact.before_delete", contact)

# 2. Suppression effective
await session.delete(contact)
await session.commit()

# 3. Hook post-suppression (nettoyage)
await self.app.hook_manager.trigger("base.contact.after_delete", contact)
```

### 4.2 Dans le Module Consommateur (`fleet`)
Le module `fleet` intercepte l'événement dans son fichier `module.py` :

```python
class Fleet(ApplicationModule):
    async def boot(self):
        # Abonnement aux hooks système
        self.app.hook_manager.register(
            "base.contact.before_delete", 
            self.on_contact_before_delete
        )
        self.app.hook_manager.register(
            "base.contact.after_delete", 
            self.on_contact_after_delete
        )

    async def on_contact_before_delete(self, contact):
        """Vérifie si le contact est actuellement chauffeur d'un véhicule."""
        async with self.app.db.get_session() as session:
            result = await session.execute(
                select(VehicleModel).where(VehicleModel.driver_id == contact.id)
            )
            vehicle = result.scalar_one_or_none()
            if vehicle:
                raise ValueError(
                    f"Impossible de supprimer le contact '{contact.name}' : "
                    f"il est assigné au véhicule immatriculé {vehicle.license_plate}."
                )

    async def on_contact_after_delete(self, contact):
        """Si un contact sans véhicule actif avait des archives, nettoie les références."""
        async with self.app.db.get_session() as session:
            await session.execute(
                update(VehicleModel)
                .where(VehicleModel.driver_id == contact.id)
                .values(driver_id=None)
            )
            await session.commit()
```

---

## 5. Résumé des Bonnes Pratiques d'Ingénierie

| Pratique | À Faire ✅ | À Proscrire ❌ |
| :--- | :--- | :--- |
| **Relations de Tables** | Colonne d'identifiant logique (`driver_id = Column(Integer)`) + Index SQL. | `ForeignKey("base_contacts.id")` entre deux modules différents. |
| **Imports de Code** | Utiliser les événements, filtres ou APIs du module tiers. | `from modules.autre_module.models import ModeleTiers` |
| **Suppression** | Émettre `before_delete` et `after_delete` et laisser les abonnés agir. | Supprimer directement des lignes dans la table d'un autre module. |
| **Communication** | Contrats de payloads JSON standardisés et documentés. | Partage d'objets mémoires non sérialisés ou couplages cachés. |

---

## 🧭 Prochaine Étape

Vous maîtrisez à présent la collaboration découplée. Découvrons les sous-systèmes techniques avancés mis à disposition par le Core :  
👉 **[Chapitre 6 : Sous-Systèmes d'Infrastructure](06_subsystems_reference.md)**
