# One-time setup: unpacks the downloaded files, saves the database password for this user and installs the packages.
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

$raw = Join-Path $root "data\raw"
New-Item -ItemType Directory -Force $raw | Out-Null
foreach ($name in "transactions", "transactions_v2", "members_v3", "train", "train_v2") {
    if (-not (Test-Path "$raw\$name.csv")) {
        $archive = Join-Path $HOME "Downloads\$name.csv.7z"
        if (-not (Test-Path $archive)) { Write-Host "MISSING: $archive"; exit 1 }
        $temp = Join-Path $raw "_unpack"
        New-Item -ItemType Directory -Force $temp | Out-Null
        & "$env:SystemRoot\System32\tar.exe" -xf $archive -C $temp
        if ($LASTEXITCODE -ne 0) { Write-Host "Could not unpack $archive"; exit 1 }
        # Some archives contain folders, so look for the file by name.
        $file = Get-ChildItem $temp -Recurse -File | Where-Object { $_.Name -eq "$name.csv" } | Select-Object -First 1
        if (-not $file) { Write-Host "No $name.csv in $archive"; exit 1 }
        Move-Item $file.FullName "$raw\$name.csv"
        Remove-Item $temp -Recurse
    }
    Write-Host ("{0}.csv: {1:N0} MB" -f $name, ((Get-Item "$raw\$name.csv").Length / 1MB))
}

$folder = Join-Path $env:APPDATA "postgresql"
$file = Join-Path $folder "pgpass.conf"
$entry = "localhost:5432:*:postgres:"
$lines = @(if (Test-Path $file) { Get-Content $file })
if (-not ($lines | Where-Object { $_.StartsWith($entry) })) {
    $secure = Read-Host "PostgreSQL password (hidden while you type)" -AsSecureString
    $plain = [System.Net.NetworkCredential]::new("", $secure).Password
    New-Item -ItemType Directory -Force $folder | Out-Null
    $lines += $entry + $plain.Replace("\", "\\").Replace(":", "\:")
    [System.IO.File]::WriteAllLines($file, [string[]]$lines)
    Write-Host "Password saved in your personal PostgreSQL password file"
}

if (-not (Test-Path ".venv")) { python -m venv .venv }
# Removes a package used by an earlier version, which Windows can block
$ErrorActionPreference = "Continue"
& .\.venv\Scripts\python -m pip uninstall --quiet --yes psycopg-binary 2>$null | Out-Null
$ErrorActionPreference = "Stop"
& .\.venv\Scripts\python -m pip install --quiet --disable-pip-version-check -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host "Package installation failed"; exit 1 }
& .\.venv\Scripts\python -c "import sys; sys.path.insert(0, 'scripts'); import db; print('Connected: ' + db.connect('postgres').execute('SHOW server_version').fetchone()[0])"
if ($LASTEXITCODE -ne 0) { Write-Host "Could not connect. If the message above mentions the password, delete $file and run this again"; exit 1 }
Write-Host "SETUP FINISHED"
