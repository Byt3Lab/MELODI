#!/usr/bin/env bash
# ==============================================================================
# MELODI ERP — Script de durcissement des permissions pour Hébergeurs Mutualisés
# ==============================================================================
# Usage : sudo ./scripts/harden_hosting.sh <dossier_melodi> <utilisateur_melodi> [groupe_melodi]
# Exemple : sudo ./scripts/harden_hosting.sh /var/www/client1 melodi melodi
#
# Ce script applique la séparation Lecture Seule (RO) / Lecture-Écriture (RW) :
# - core/, base/, scripts/, main.py, hosting.json -> root:<groupe> (lecture seule)
# - storage/, config/, modules/, vendor/          -> <user>:<groupe> (lecture/écriture)
# ==============================================================================

set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "[ERREUR] Ce script doit être exécuté en tant que root (sudo)." >&2
  exit 1
fi

if [[ $# -lt 2 ]]; then
  echo "Usage: sudo $0 <melodi_dir> <melodi_user> [melodi_group]" >&2
  exit 1
fi

MELODI_DIR="$(cd "$1" && pwd)"
MELODI_USER="$2"
MELODI_GROUP="${3:-$2}"

if [[ ! -f "${MELODI_DIR}/main.py" ]] || [[ ! -d "${MELODI_DIR}/core" ]]; then
  echo "[ERREUR] '${MELODI_DIR}' ne semble pas être un répertoire MELODI ERP valide." >&2
  exit 1
fi

echo "[MELODI] Durcissement du répertoire : ${MELODI_DIR} (utilisateur runtime: ${MELODI_USER}:${MELODI_GROUP})"

# 1. Verrouiller la racine et les dossiers système en lecture seule (root:MELODI_GROUP)
chown root:"${MELODI_GROUP}" "${MELODI_DIR}"
chmod 755 "${MELODI_DIR}"

for item in core base scripts main.py requirements.txt hosting.json hosting.config; do
  if [[ -e "${MELODI_DIR}/${item}" ]]; then
    chown -R root:"${MELODI_GROUP}" "${MELODI_DIR}/${item}"
    chmod -R u=rwX,g=rX,o= "${MELODI_DIR}/${item}"
    echo "  [RO] ${item}"
  fi
done

# 2. Laisser les dossiers de données client & modularité en lecture/écriture
for rw_dir in storage config modules vendor; do
  mkdir -p "${MELODI_DIR}/${rw_dir}"
  chown -R "${MELODI_USER}:${MELODI_GROUP}" "${MELODI_DIR}/${rw_dir}"
  chmod -R u=rwX,g=rX,o= "${MELODI_DIR}/${rw_dir}"
  echo "  [RW] ${rw_dir}/"
done

echo "[MELODI] Durcissement terminé."
echo "  Conseil : ajoutez MELODI_HOSTING_REQUIRED=1 et PYTHONDONTWRITEBYTECODE=1 dans votre service systemd/Docker/Passenger."
