<#
.SYNOPSIS
Script d'installation et de configuration de PostgreSQL pour MELODI sous Windows.

.DESCRIPTION
Ce script vérifie si PostgreSQL est installé. Si ce n'est pas le cas, il tente de l'installer via l'outil "winget".
Il configure ensuite la base de données et l'utilisateur "melodi".
Veuillez l'exécuter dans une console PowerShell en tant qu'Administrateur.
#>

# 1. Vérifier que le script est exécuté en tant qu'Administrateur
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (!$isAdmin) {
    Write-Warning "Ce script doit être exécuté en tant qu'Administrateur (Clic droit -> Exécuter en tant qu'Administrateur)."
    Exit
}

# 2. Vérifier si PostgreSQL est installé (psql dans le PATH)
$psqlPath = Get-Command psql -ErrorAction SilentlyContinue

if (!$psqlPath) {
    Write-Host "PostgreSQL n'a pas été trouvé sur ce système." -ForegroundColor Yellow
    Write-Host "Tentative d'installation automatique via 'winget'..." -ForegroundColor Cyan
    
    # Installation de PostgreSQL avec winget
    winget install --id PostgreSQL.PostgreSQL -e --accept-source-agreements --accept-package-agreements
    
    # Recharger les variables d'environnement (PATH) pour détecter psql
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    
    $psqlPath = Get-Command psql -ErrorAction SilentlyContinue
    if (!$psqlPath) {
        # Fallback pour le PATH standard de Postgres si winget ne l'ajoute pas directement
        $env:Path += ";C:\Program Files\PostgreSQL\16\bin;C:\Program Files\PostgreSQL\15\bin"
        $psqlPath = Get-Command psql -ErrorAction SilentlyContinue
        
        if (!$psqlPath) {
            Write-Error "Impossible de trouver 'psql'. Veuillez installer PostgreSQL manuellement ou l'ajouter à vos variables d'environnement (PATH), puis relancer ce script."
            Exit
        }
    }
} else {
    Write-Host "PostgreSQL est déjà installé sur ce système." -ForegroundColor Green
}

# Assurez-vous que le service tourne
Write-Host "Démarrage du service PostgreSQL (s'il n'est pas déjà lancé)..." -ForegroundColor Cyan
Get-Service -Name "postgresql*" | Start-Service -ErrorAction SilentlyContinue

# 3. Configuration de l'utilisateur et de la base de données
Write-Host "Configuration de l'utilisateur et de la base de données..." -ForegroundColor Cyan
Write-Host "NOTE : Il est possible qu'on vous demande le mot de passe de l'utilisateur 'postgres' défini lors de l'installation." -ForegroundColor Yellow

# Définition / Mise à jour du mot de passe pour postgres
& psql -U postgres -c "ALTER USER postgres WITH PASSWORD 'admin123';"

# Création de l'utilisateur melodi (ignorer s'il existe déjà)
& psql -U postgres -c "DO `$do`$ BEGIN IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'melodi') THEN CREATE ROLE melodi LOGIN SUPERUSER PASSWORD 'admin123'; END IF; END `$do`$;"

# Création de la base de données melodidb (ignorer si elle existe déjà)
$dbExists = & psql -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='melodidb'"
if ($dbExists -ne "1") {
    & psql -U postgres -c "CREATE DATABASE melodidb;"
}

Write-Host "L'installation et la configuration de PostgreSQL sous Windows sont terminées avec succès !" -ForegroundColor Green
