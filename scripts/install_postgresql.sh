#!/bin/bash

# Vérifier que le script est exécuté en tant que root
if [ "$(id -u)" -ne 0 ]; then
    echo "Ce script doit être exécuté en tant que root (ex: sudo ./run.py --s install_postgresql)"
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
# On utilise "sudo -u postgres" pour exécuter une commande spécifique sous l'identité de l'utilisateur postgres
sudo -u postgres createuser --superuser melodi 2>/dev/null || true
sudo -u postgres createdb melodidb 2>/dev/null || true

# Définition des mots de passe
sudo -u postgres psql -c "ALTER USER postgres WITH PASSWORD 'admin123';"
sudo -u postgres psql -c "ALTER USER melodi WITH PASSWORD 'admin123';"

echo "L'installation et la configuration de PostgreSQL sont terminées avec succès !"
