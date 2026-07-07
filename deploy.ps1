# Host launcher (Windows / PowerShell). The only host requirement is Docker: the
# whole deployment runs inside a container that bundles gcloud, terraform and
# python. macOS / Linux users run deploy.sh instead.
#
# Optional Google sign-in config (passed through to the container):
#   $Env:GOOGLE_SIGNIN_CLIENT_ID, $Env:GOOGLE_SIGNIN_CLIENT_SECRET
# Optional first-admin bootstrap (dev): $Env:ADMIN_BOOTSTRAP_EMAIL
$ErrorActionPreference = "Stop"

$Image = "tfm-iadata-deployer:latest"
$GcloudVolume = "tfm-iadata-gcloud"
$Here = $PSScriptRoot

function Test-DockerRunning {
  docker info 2>$null 1>$null
  return ($LASTEXITCODE -eq 0)
}

# 1) Ensure the Docker daemon is running; try to start Docker Desktop if not.
if (-not (Test-DockerRunning)) {
  Write-Host "Docker is not running. Attempting to start Docker Desktop..."
  $dockerExe = Join-Path $Env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
  if (Test-Path $dockerExe) {
    Start-Process $dockerExe
  } else {
    Write-Host "Docker Desktop was not found at the default path; start it manually."
  }
  Write-Host -NoNewline "Waiting for Docker to start"
  $n = 0
  while (-not (Test-DockerRunning)) {
    Start-Sleep -Seconds 2
    Write-Host -NoNewline "."
    $n++
    if ($n -gt 90) {
      Write-Host ""
      throw "Docker did not start in time. Start Docker Desktop and re-run."
    }
  }
  Write-Host " ready."
}

# 2) Build the deployer image on first run (cached afterwards).
# `docker images -q` prints the id if present and nothing otherwise, without
# writing to stderr — so it won't trip $ErrorActionPreference="Stop" the way
# `docker image inspect` does on a missing image (first run).
if (-not (docker images -q $Image)) {
  Write-Host ">>> Building the deployer image (first run only)..."
  docker build -t $Image (Join-Path $Here "deploy")
}

# 3) Run the deployment inside the container. -it for the interactive prompts and
#    the browser code-flow login; the named volume persists gcloud credentials.
docker run -it --rm `
  -v "${Here}:/workspace" `
  -v "${GcloudVolume}:/root/.config/gcloud" `
  -w /workspace `
  -e GOOGLE_SIGNIN_CLIENT_ID="$Env:GOOGLE_SIGNIN_CLIENT_ID" `
  -e GOOGLE_SIGNIN_CLIENT_SECRET="$Env:GOOGLE_SIGNIN_CLIENT_SECRET" `
  -e ADMIN_BOOTSTRAP_EMAIL="$Env:ADMIN_BOOTSTRAP_EMAIL" `
  $Image bash deploy/run.sh
