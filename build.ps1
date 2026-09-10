# MELODI ERP Build Script for Windows PowerShell

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$PythonBin = "python"

if (Get-Command python3 -ErrorAction SilentlyContinue) {
    $PythonBin = "python3"
}

& $PythonBin "$ScriptDir\scripts\build.py" $args
