param(
    [switch]$RebuildWeb,
    [switch]$SkipBrowser,
    [switch]$Run,
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

function Resolve-BasePython {
    $candidates = @(
        @{ Exe = "py"; PrefixArgs = @("-3.12") },
        @{ Exe = "py"; PrefixArgs = @("-3") },
        @{ Exe = "python"; PrefixArgs = @() }
    )

    foreach ($cand in $candidates) {
        $cmd = Get-Command $cand.Exe -ErrorAction SilentlyContinue
        if (-not $cmd) { continue }
        # Skip Windows Store alias stub if present
        if ($cmd.Source -like "*\Microsoft\WindowsApps\python.exe") { continue }

        try {
            & $cmd.Source @($cand.PrefixArgs) --version *> $null
            if ($LASTEXITCODE -eq 0) {
                return @{ Exe = $cmd.Source; PrefixArgs = $cand.PrefixArgs }
            }
        } catch {
            continue
        }
    }

    throw "Python 3 was not found. Install Python 3.12 from https://www.python.org/downloads/ and re-run install-bintu.ps1."
}

$VenvDir = Join-Path $RepoRoot ".venv1"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment at .venv1..."
    $py = Resolve-BasePython
    & $py.Exe @($py.PrefixArgs) -m venv $VenvDir
}

Write-Host "Upgrading pip and installing Python requirements..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $RepoRoot "requirements.txt")

if (-not $SkipBrowser) {
    Write-Host "Ensuring Playwright Chromium is installed..."
    & $VenvPython -m playwright install chromium
}

$EnvFile = Join-Path $RepoRoot ".env"
$EnvExample = Join-Path $RepoRoot ".env.example"
if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created .env from .env.example — review and set your environment variables before production use."
}

$WebDir = Join-Path $RepoRoot "web"
$DistIndex = Join-Path $WebDir "dist\index.html"

if ((Test-Path $WebDir) -and ($RebuildWeb -or -not (Test-Path $DistIndex))) {
    $npmCmd = Get-Command "npm" -ErrorAction SilentlyContinue
    if ($npmCmd) {
        Write-Host "Building frontend bundle (web/dist)..."
        Push-Location $WebDir
        try {
            if (-not (Test-Path (Join-Path $WebDir "node_modules"))) {
                npm ci
            }
            npm run build
        } finally {
            Pop-Location
        }
    } elseif (-not (Test-Path $DistIndex)) {
        Write-Warning "web/dist/index.html is missing and npm was not found. Pre-build web/dist or install Node.js to build the UI."
    }
}

Write-Host "Bintu installation complete."

if ($Run) {
    $Url = "http://${BindHost}:${Port}"
    Write-Host "Starting Bintu unified server at $Url ..."
    Start-Process $Url | Out-Null
    & $VenvPython -m uvicorn main:app --host $BindHost --port $Port
}
