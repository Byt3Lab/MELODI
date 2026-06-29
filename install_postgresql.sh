#!/bin/bash

# Vérifier que le script est exécuté en tant que root
if [ "$(id -u)" -ne 0 ]; then
    echo "Ce script doit être exécuté en tant que root (ex: sudo ./install_postgresql.sh)"
    exit 1
fi

# Vérifier si PostgreSQL est déjà installé
if command -v psql > /dev/null 2>&1; then
    echo "PostgreSQL est déjà installé sur ce système. L'installation sera ignorée."
else
    echo "Mise à jour des paquets et installation de PostgreSQL..."
    apt update
    apt install postgresql postgresql-contrib -y
fi

echo "Démarrage et activation du service PostgreSQL..."
systemctl start postgresql
systemctl enable postgresql

echo "Configuration de l'utilisateur et de la base de données..."
# On utilise "sudo -u postgres" pour exécuter une commande spécifique sous l'identité de l'utilisateur postgres, 
# ce qui évite d'ouvrir un sous-shell bloquant.

# Création d'un utilisateur dédié (remplacez 'melodi' par le nom d'utilisateur souhaité si différent de postgres)
# Le "|| true" permet d'éviter que le script plante si l'utilisateur existe déjà
sudo -u postgres createuser --superuser melodi 2>/dev/null || true

# Création de la base de données (ne plante pas si elle existe déjà)
sudo -u postgres createdb melodidb 2>/dev/null || true

# Définition des mots de passe (pour postgres et pour le nouvel utilisateur)
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'admin123';"
sudo -u postgres psql -c "ALTER USER melodi WITH PASSWORD 'admin123';"

echo "L'installation et la configuration de PostgreSQL sont terminées avec succès !"
