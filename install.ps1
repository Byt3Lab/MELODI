$Host.UI.RawUI.WindowTitle = "Assistant de Demarrage MELODI"

# =====================================================================
# ÉTAPE 1 : Vérification et installation automatique de Python
# =====================================================================
try {
    $pythonVersion = python --version 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[✓] $pythonVersion est deja installe." -ForegroundColor Green
    } else {
        throw "Python not found"
    }
} catch {
    Write-Host "⚠️ Python n'est pas detecte sur ce systeme Windows." -ForegroundColor Yellow
    Write-Host "[*] Lancement du telechargement automatique de l'installateur Python..." -ForegroundColor Cyan

    $PYTHON_URL = "https://www.python.org/ftp/python/3.11.4/python-3.11.4-amd64.exe"
    $INSTALLER_NAME = "python_installer.exe"

    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $PYTHON_URL -OutFile $INSTALLER_NAME
    } catch {
        Write-Host "❌ ERREUR : Le telechargement de l'installateur Python a echoue." -ForegroundColor Red
        Write-Host "Verifiez votre connexion internet." -ForegroundColor Red
        Read-Host -Prompt "Appuyez sur Entree pour quitter..."
        Exit
    }

    if (-not (Test-Path $INSTALLER_NAME)) {
        Write-Host "❌ ERREUR : Le telechargement de l'installateur Python a echoue." -ForegroundColor Red
        Read-Host -Prompt "Appuyez sur Entree pour quitter..."
        Exit
    }

    Write-Host "[✓] Telechargement reussi. Installation silencieuse en cours..." -ForegroundColor Green
    Write-Host "[*] Veuillez patienter (cela peut prendre une minute)..." -ForegroundColor Cyan

    Start-Process -FilePath $INSTALLER_NAME -ArgumentList "/quiet InstallAllUsers=1 PrependPath=1 Include_test=0" -Wait -NoNewWindow

    Remove-Item -Path $INSTALLER_NAME -Force

    $env:Path = "$env:ProgramFiles\Python311\;$env:ProgramFiles\Python311\Scripts\;$env:Path"

    try {
        $pythonVersion = python --version 2>&1
        if ($LASTEXITCODE -eq 0) {
            Write-Host "[✓] Python a ete installe et configure avec succes !" -ForegroundColor Green
        } else {
            throw "Python still not found"
        }
    } catch {
        Write-Host "❌ ERREUR : L'installation automatique a echoue ou necessite un redemarrage du terminal." -ForegroundColor Red
        Write-Host "Veuillez installer Python manuellement depuis https://www.python.org" -ForegroundColor Red
        Read-Host -Prompt "Appuyez sur Entree pour quitter..."
        Exit
    }
}

# =====================================================================
# ÉTAPE 2 : Gestion de l'environnement virtuel (venv)
# =====================================================================
if (-not (Test-Path "venv")) {
    Write-Host "[*] Creation de l'environnement virtuel venv..." -ForegroundColor Cyan
    python -m venv venv
    if ($LASTEXITCODE -ne 0) {
        Write-Host "❌ ERREUR : Impossible de creer l'environnement virtuel." -ForegroundColor Red
        Read-Host -Prompt "Appuyez sur Entree pour quitter..."
        Exit
    }
}

# =====================================================================
# ÉTAPE 3 : Activation et exécution du projet MELODI
# =====================================================================
Write-Host "[*] Activation de l'environnement virtuel..." -ForegroundColor Cyan
. .\venv\Scripts\Activate.ps1

Write-Host "[*] Demarrage du script d'installation..." -ForegroundColor Cyan
python -m scripts.install

if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Le script Python s'est arrete avec une erreur." -ForegroundColor Red
    Read-Host -Prompt "Appuyez sur Entree pour quitter..."
    Exit
}

Write-Host "[✓] Processus termine avec succes." -ForegroundColor Green
Read-Host -Prompt "Appuyez sur Entree pour quitter..."
