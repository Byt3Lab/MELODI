#!/bin/bash

# =====================================================================
# ÉTAPE 1 : Vérification et installation automatique de Python
# =====================================================================
if ! command -v python3 &> /dev/null; then
    echo "⚠️ Python 3 n'est pas détecté. Lancement de l'installation automatique..."
    
    # Mise à jour des dépôts
    sudo apt update
    
    # Installation de Python 3 et de son module d'environnement virtuel
    sudo apt install python3 python3-venv python3-pip -y
    
    if [ $? -eq 0 ]; then
        echo "[✓] Python 3 a été installé avec succès !"
    else
        echo "❌ ERREUR : L'installation automatique de Python a échoué."
        echo "Vérifiez votre connexion internet ou vos droits sudo."
        exit 1
    fi
else
    echo "[✓] Python 3 est déjà installé."
fi

# Sécurité supplémentaire : Vérifier si python3-venv est bien présent
# (Sur certaines distributions, Python est là mais pas le module venv)
if ! python3 -c "import venv" &> /dev/null; then
    echo "⚠️ Le module python3-venv est manquant. Installation en cours..."
    sudo apt update && sudo apt install python3-venv -y
fi

# =====================================================================
# ÉTAPE 2 : Gestion de l'environnement virtuel (venv)
# =====================================================================
if [ ! -d "venv" ]; then
    echo "[*] Création de l'environnement virtuel..."
    python3 -m venv venv
fi

# =====================================================================
# ÉTAPE 3 : Activation et exécution du projet MELODI
# =====================================================================
echo "[*] Activation de l'environnement virtuel..."
source venv/bin/activate

echo "[*] Démarrage du script d'installation..."
python3 -m scripts.install