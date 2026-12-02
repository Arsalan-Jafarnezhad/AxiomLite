$ErrorActionPreference = "Stop"

$BaseImage = "python:3.15.2-slim-bookworm"
$TargetImage = "questions-python:3.15.2"
$RepositoryRoot = Split-Path -Parent $PSScriptRoot
$DockerContext = Join-Path $RepositoryRoot "configuration/questions/docker/python"
$Dockerfile = Join-Path $DockerContext "Dockerfile"

# Pull the official Python base only when it is not already cached locally.
docker image inspect $BaseImage *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Base image is not cached. Downloading it once: $BaseImage"
    docker pull $BaseImage
    if ($LASTEXITCODE -ne 0) {
        throw "Could not pull the Python base image. Check Docker and the network, then retry."
    }
}

# The Dockerfile has no RUN/package-install steps, and the build is forced offline.
docker build `
    --pull=false `
    --network=none `
    --tag $TargetImage `
    --file $Dockerfile `
    $DockerContext

if ($LASTEXITCODE -ne 0) {
    throw "Could not build $TargetImage."
}

docker image inspect $TargetImage --format "Built image: {{.RepoTags}} | {{.Id}}"
