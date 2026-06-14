@echo off
setlocal enabledelayedexpansion

title Assistant de Demarrage MELODI

REM =====================================================================
REM ÉTAPE 1 : Vérification et installation automatique de Python
REM =====================================================================
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ⚠️ Python n'est pas detecte sur ce systeme Windows.
    echo [*] Lancement du telechargement automatique de l'installateur Python...
    
    REM Définition de l'URL de l'installateur officiel Windows (Python 3.11 stable)
    set "PYTHON_URL=https://www.python.org/ftp/python/3.11.4/python-3.11.4-amd64.exe"
    set "INSTALLER_NAME=python_installer.exe"
    
    REM Téléchargement transparent via PowerShell (intégré nativement à Windows)
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; (New-Object System.Net.WebClient).DownloadFile('!PYTHON_URL!', '!INSTALLER_NAME!')"
    
    if not exist !INSTALLER_NAME! (
        echo ❌ ERREUR : Le telechargement de l'installateur Python a echoue.
        echo Verifiez votre connexion internet.
        goto error
    )
    
    echo [✓] Telechargement reussi. Installation silencieuse en cours...
    echo [*] Veuillez patienter ^(cela peut prendre une minute^)...
    
    REM Installation silencieuse (/quiet), ajoute Python au PATH global (PrependPath=1)
    start /wait !INSTALLER_NAME! /quiet InstallAllUsers=1 PrependPath=1 Include_test=0
    
    REM Nettoyage du fichier d'installation
    del !INSTALLER_NAME!
    
    REM Forcer la mise à jour immédiate des variables d'environnement dans ce terminal
    set "PATH=%ProgramFiles%\Python311\;%ProgramFiles%\Python311\Scripts\;%PATH%"
    
    REM Re-vérification après tentative d'installation
    python --version >nul 2>&1
    if !errorlevel! neq 0 (
        echo ❌ ERREUR : L'installation automatique a echoue ou necessite un redemarrage du terminal.
        echo Veuillez installer Python manuellement depuis https://www.python.org
        goto error
    ) else (
        echo [✓] Python a ete installe et configure avec succes !
    )
) else (
    for /f "tokens=*" %%i in ('python --version') do set PY_VER=%%i
    echo [✓] !PY_VER! est deja installe.
)

REM =====================================================================
REM ÉTAPE 2 : Gestion de l'environnement virtuel (venv)
REM =====================================================================
if not exist venv (
    echo [*] Creation de l'environnement virtuel venv...
    python -m venv venv
    if !errorlevel! neq 0 (
        echo ❌ ERREUR : Impossible de creer l'environnement virtuel.
        goto error
    )
)

REM =====================================================================
REM ÉTAPE 3 : Activation et exécution du projet MELODI
REM =====================================================================
echo [*] Activation de l'environnement virtuel...
call venv\Scripts\activate.bat

echo [*] Demarrage du script d'installation...
python -m scripts.install

if !errorlevel! neq 0 (
    echo ❌ Le script Python s'est arrete avec une erreur.
    goto error
)

echo [✓] Processus termine avec succes.
pause
exit /b 0

:error
echo.
echo Processus interrompu suite a une erreur.
pause
exit /b 1