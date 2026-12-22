# Installe le connecteur dans le profil de l'utilisateur. Aucun droit administrateur requis.
$ErrorActionPreference = 'Stop'
try {
    $cible = Join-Path $env:LOCALAPPDATA 'ComptaClients\app'
    $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
    if (-not $uv) {
        Write-Host 'Installation de uv (outil Python, editeur Astral)...'
        winget install --id astral-sh.uv -e --scope user --accept-source-agreements --accept-package-agreements
        $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' + [Environment]::GetEnvironmentVariable('Path', 'Machine')
        $uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
        if (-not $uv) { throw 'uv est introuvable. Fermer cette fenetre et relancer Installer.' }
    }
    New-Item -ItemType Directory -Force $cible | Out-Null
    foreach ($f in 'noyau.py','serveur.py','ecriture.py','droits.py','mettre_a_jour.py','version.txt','adresse_maj.txt','verrou.py','dossiers.py','ajouter_client.py','retirer_anciens.py','pyproject.toml','uv.lock') {
        Copy-Item (Join-Path $PSScriptRoot $f) $cible -Force
    }
    & $uv sync --frozen --managed-python --directory $cible
    if ($LASTEXITCODE -ne 0) { throw 'L''installation des composants a echoue. Quitter completement Claude, puis relancer.' }
    & "$cible\.venv\Scripts\python.exe" "$cible\dossiers.py"
    if ($LASTEXITCODE -ne 0) { throw 'La creation du dossier Pepps a echoue.' }
    $shell = New-Object -ComObject WScript.Shell
    $dossier = Join-Path $env:USERPROFILE 'Compta clients'
    foreach ($r in @(@('Ajouter un client','ajouter_client.py'), @('Droits du client','droits.py'), @('Mettre a jour','mettre_a_jour.py'), @('Retirer les anciens connecteurs','retirer_anciens.py'))) {
        $l = $shell.CreateShortcut((Join-Path $dossier ($r[0] + '.lnk')))
        $l.TargetPath = "$cible\.venv\Scripts\pythonw.exe"
        $l.Arguments = '"' + "$cible\" + $r[1] + '"'
        $l.WorkingDirectory = $cible
        $l.Save()
    }
    Write-Host "`nInstallation terminee."
    explorer.exe $dossier
} catch {
    Write-Host "`nECHEC : $($_.Exception.Message)" -ForegroundColor Red
}
