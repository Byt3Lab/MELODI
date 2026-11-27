#!/bin/bash
set -e

OS_NAME="$(uname -s)"

if [ "$OS_NAME" = "Darwin" ]; then
    if [ "$(id -u)" -eq 0 ]; then
        echo "Sur macOS, exécutez ce script sans sudo (Homebrew refuse l'exécution en tant que root)."
        exit 1
    fi

    if ! command -v brew > /dev/null 2>&1; then
        echo "Erreur : Homebrew est requis pour installer PostgreSQL automatiquement sur macOS (https://brew.sh)."
        exit 1
    fi

    PG_FORMULA="postgresql@16"
    if ! command -v psql > /dev/null 2>&1; then
        echo "Installation de PostgreSQL via Homebrew ($PG_FORMULA)..."
        brew install "$PG_FORMULA"
    else
        echo "PostgreSQL est déjà installé sur ce système. L'installation sera ignorée."
    fi

    BREW_PREFIX="$(brew --prefix)"
    if [ -d "$BREW_PREFIX/opt/$PG_FORMULA/bin" ]; then
        export PATH="$BREW_PREFIX/opt/$PG_FORMULA/bin:$PATH"
    fi

    echo "Démarrage du service PostgreSQL via brew services..."
    brew services start "$PG_FORMULA" 2>/dev/null || brew services start postgresql 2>/dev/null || true

    echo "Configuration de l'utilisateur et de la base de données..."
    createuser --superuser melodi 2>/dev/null || true
    createdb melodidb 2>/dev/null || true

    psql -d postgres -c "ALTER USER melodi WITH PASSWORD 'admin123';" 2>/dev/null || true
    psql -d postgres -c "ALTER USER postgres WITH PASSWORD 'admin123';" 2>/dev/null || true

    echo "L'installation et la configuration de PostgreSQL sous macOS sont terminées avec succès !"
    exit 0
fi

# ---- Linux (Debian / Ubuntu) ----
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
