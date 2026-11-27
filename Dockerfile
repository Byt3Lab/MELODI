# Image de base Python 3.12 légère
FROM python:3.12-slim

# Configuration des variables d'environnement
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=5000

# Répertoire de travail dans le conteneur
WORKDIR /app

# Installation des dépendances système requises (PostgreSQL client pour backups, psycopg2, reportlab, zbar, curl)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    postgresql-client \
    zbar-tools \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Création d'un utilisateur système non-root dédié
RUN groupadd --system --gid 10001 melodi && \
    useradd --system --uid 10001 --gid melodi --home-dir /app --shell /usr/sbin/nologin melodi

# Copie et installation des dépendances Python
COPY requirements.txt /app/
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copie du code source du projet
COPY --chown=melodi:melodi . /app/

# Pré-création des dossiers runtime pour garantir les permissions sur les volumes Docker
RUN mkdir -p /app/storage /app/config /app/modules /app/vendor && \
    chown -R melodi:melodi /app/storage /app/config /app/modules /app/vendor

# Bascule sur l'utilisateur non-root
USER melodi

# Exposition du port Web de MELODI (5000)
EXPOSE 5000

# Healthcheck léger de l'application
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://localhost:5000/api/base/ping || exit 1

# Commande de démarrage par défaut via le mini-superviseur (Hypercorn + hot reload + SIGTERM Docker)
CMD ["python3", "-m", "scripts.start", "--plateform", "docker", "--env", "prod", "--port", "5000", "--service_name", "melodi_app", "--host", "0.0.0.0"]
