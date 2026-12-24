param(
    [Parameter(Mandatory = $true)]
    [string]$HostUrl,
    [int]$Users = 40,
    [int]$SpawnRate = 5,
    [string]$RunTime = "2m"
)

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$locustFile = Join-Path $PSScriptRoot "locustfile.py"
$reportDirectory = Join-Path $projectRoot "reports"

if ($Users -lt 1 -or $SpawnRate -lt 1) {
    throw "Users and SpawnRate must both be positive integers."
}

New-Item -ItemType Directory -Force $reportDirectory | Out-Null
locust -f $locustFile --host $HostUrl --headless -u $Users -r $SpawnRate --run-time $RunTime --csv (Join-Path $reportDirectory "locust")
