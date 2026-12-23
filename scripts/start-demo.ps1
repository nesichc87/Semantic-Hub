<#
.SYNOPSIS
    Start the Semantic Hub for a demo and wait until the seed sources are loaded.

.DESCRIPTION
    Starts uvicorn in a separate window, waits until the API responds and
    then resolves one identifier per shipped seed source until it is loaded.
    The sources come from the catalog: after one start with network access,
    they are read from the file cache, so later starts work offline.
    If a seed source is not active or cannot be loaded, the script stops
    the server again and explains what to do. Finally opens the demo page.

.PARAMETER Port
    Port for uvicorn (default: 8000).

.PARAMETER LoadTimeoutSec
    How long to wait for all seed sources to be loaded (default: 120).

.EXAMPLE
    .\scripts\start-demo.ps1
#>
param(
    [int]$Port = 8000,

    [int]$LoadTimeoutSec = 120
)

$ErrorActionPreference = "Stop"

$repoDir = Split-Path -Parent $PSScriptRoot
$python = Join-Path $repoDir ".venv\Scripts\python.exe"
$baseUrl = "http://127.0.0.1:$Port"

# One identifier per shipped seed source (app/catalog/seed.json).
$probes = [ordered]@{
    kbl  = "kbl:Component"
    vec  = "vec:PartVersion"
    qudt = "qudt:unit:M"
    dppo = "dppo:dpp-core:ComponentDPP"
}

# HTTP status of a GET request; 0 if nothing answers.
function Get-Status([string]$url) {
    try {
        return (Invoke-WebRequest -UseBasicParsing -Uri $url -TimeoutSec 60).StatusCode
    } catch [System.Net.WebException] {
        if ($null -eq $_.Exception.Response) {
            return 0
        }
        return [int]$_.Exception.Response.StatusCode
    }
}

if (-not (Test-Path $python -PathType Leaf)) {
    Write-Host "Python not found: $python. Create the virtual environment first." -ForegroundColor Red
    exit 1
}

# Refuse to start if another server already uses the port, because the
# checks would otherwise hit that server and its catalog.
if ((Get-Status "$baseUrl/health") -ne 0) {
    Write-Host "A server is already running on port $Port. Stop it first." -ForegroundColor Red
    exit 1
}

# The child process inherits the environment, e.g. SEMANTIC_HUB_SEED_SOURCES.
$server = Start-Process -FilePath $python `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--port", "$Port" `
    -WorkingDirectory $repoDir `
    -PassThru

$deadline = (Get-Date).AddSeconds(30)
while ((Get-Status "$baseUrl/health") -eq 0) {
    if ((Get-Date) -gt $deadline) {
        Stop-Process -Id $server.Id
        Write-Host "API did not respond within 30 seconds; the server was stopped." -ForegroundColor Red
        exit 1
    }
    Start-Sleep -Milliseconds 500
}

# Until the worker has loaded a source, its identifiers answer 503.
Write-Host "Waiting for the seed sources:"
$deadline = (Get-Date).AddSeconds($LoadTimeoutSec)
$notActive = @()
$notLoaded = @()
foreach ($source in $probes.Keys) {
    $path = "/api/resolve/" + $probes[$source]
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    while ($true) {
        $status = Get-Status "$baseUrl$path"
        if ($status -ne 503 -or (Get-Date) -gt $deadline) {
            break
        }
        Start-Sleep -Milliseconds 500
    }
    if ($status -eq 200) {
        $state = "loaded"
    } elseif ($status -eq 404) {
        $state = "not active"
        $notActive += $source
    } else {
        $state = "not loaded"
        $notLoaded += $source
    }
    Write-Host ("  {0,-5} {1,-30} {2,3} {3,6} ms  {4}" -f $source, $probes[$source], $status, $watch.ElapsedMilliseconds, $state)
}

if ($notActive.Count -gt 0 -or $notLoaded.Count -gt 0) {
    Stop-Process -Id $server.Id
    Write-Host ""
    if ($notActive.Count -gt 0) {
        Write-Host ("The seed sources {0} are not active in the source catalog." -f ($notActive -join ", "))
        Write-Host "- New, empty catalog: set the variable and run this script again:"
        Write-Host ('    $env:SEMANTIC_HUB_SEED_SOURCES = ''{0}''' -f ($probes.Keys -join ","))
        Write-Host "- Catalog already in use: log in as admin in the web application and"
        Write-Host "  activate them on the page ""Seed sources"" (or with the source API)."
    }
    if ($notLoaded.Count -gt 0) {
        Write-Host ("The seed sources {0} could not be loaded (e.g. no network at the first start)." -f ($notLoaded -join ", "))
        Write-Host "Start once with network access. The details page of each source in the web application lists the load attempts."
    }
    Write-Host "The server was stopped." -ForegroundColor Red
    exit 1
}

Start-Process "$baseUrl/ui/"
