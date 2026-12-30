```powershell
$ErrorActionPreference = "Stop"

# Expected EKS cluster
$ExpectedCluster = "ecommerce-dev-eks"

# Find project root
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..\..")).Path

function Read-EnvFile($path) {
    if (-not (Test-Path $path)) {
        throw "Environment file not found: $path"
    }

    $result = @{}

    foreach ($line in Get-Content $path) {
        if ($line -match '^\s*#' -or $line -match '^\s*$') {
            continue
        }

        if ($line -match '^([^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim()

            $result[$key] = $value
        }
    }

    return $result
}

function Assert-RequiredVariables($data, $required, $fileName) {
    foreach ($key in $required) {
        if (-not $data.ContainsKey($key) -or
            [string]::IsNullOrWhiteSpace($data[$key])) {
            throw "Missing or empty variable '$key' in $fileName"
        }
    }
}

function Create-Secret($name, $values) {
    foreach ($key in $values.Keys) {
        if ([string]::IsNullOrWhiteSpace([string]$values[$key])) {
            throw "Empty value detected for $key in Secret $name"
        }
    }

    $tempEnv = Join-Path $env:TEMP "$name-$([guid]::NewGuid().ToString('N')).env"
    $tempYaml = Join-Path $env:TEMP "$name-$([guid]::NewGuid().ToString('N')).yaml"

    try {
        $lines = foreach ($key in $values.Keys) {
            "$key=$($values[$key])"
        }

        $lines | Set-Content $tempEnv -Encoding ascii

        $yaml = & kubectl create secret generic $name `
            --namespace ecommerce `
            --from-env-file="$tempEnv" `
            --dry-run=client -o yaml

        if ($LASTEXITCODE -ne 0) {
            throw "Failed to generate Secret YAML: $name"
        }

        $yaml | Set-Content $tempYaml -Encoding ascii

        & kubectl apply -f $tempYaml

        if ($LASTEXITCODE -ne 0) {
            throw "Failed to apply Secret: $name"
        }

        Write-Host "Successfully created/updated Secret: $name"
    }
    finally {
        Remove-Item $tempEnv, $tempYaml -Force -ErrorAction SilentlyContinue
    }
}

# Read environment files
$db = Read-EnvFile (Join-Path $root "infrastructure\kubernetes\database\postgres-credentials.env")
$mq = Read-EnvFile (Join-Path $root "infrastructure\kubernetes\messaging\rabbitmq-credentials.env")
$app = Read-EnvFile (Join-Path $root "infrastructure\kubernetes\application-secrets.env")

# Validate all required variables before applying anything
Assert-RequiredVariables $db @(
    "POSTGRES_ADMIN_PASSWORD",
    "POSTGRES_PRODUCT_PASSWORD",
    "POSTGRES_USER_PASSWORD",
    "POSTGRES_ORDER_PASSWORD",
    "POSTGRES_INVENTORY_PASSWORD"
) "postgres-credentials.env"

Assert-RequiredVariables $mq @(
    "RABBITMQ_USER",
    "RABBITMQ_PASSWORD"
) "rabbitmq-credentials.env"

Assert-RequiredVariables $app @(
    "PRODUCT_DATABASE_URL",
    "USER_DATABASE_URL",
    "ORDER_DATABASE_URL",
    "INVENTORY_DATABASE_URL",
    "RABBITMQ_URL",
    "USER_SERVICE_SECRET_KEY"
) "application-secrets.env"

# Confirm the Kubernetes context before applying Secrets
$context = & kubectl config current-context

if ($LASTEXITCODE -ne 0 -or
    $context -notmatch [regex]::Escape($ExpectedCluster)) {
    throw "Wrong Kubernetes context. Expected an EKS context containing '$ExpectedCluster'. No Secrets were applied."
}

Write-Host "Environment variable validation successful."
Write-Host "EKS context validation successful."

# Create infrastructure Secrets
Create-Secret "postgres-secret" $db
Create-Secret "rabbitmq-secret" $mq

# Create application Secrets
Create-Secret "product-secret" @{
    DATABASE_URL = $app.PRODUCT_DATABASE_URL
}

Create-Secret "user-secret" @{
    DATABASE_URL = $app.USER_DATABASE_URL
    SECRET_KEY = $app.USER_SERVICE_SECRET_KEY
}

Create-Secret "order-secret" @{
    DATABASE_URL = $app.ORDER_DATABASE_URL
    RABBITMQ_URL = $app.RABBITMQ_URL
}

Create-Secret "inventory-secret" @{
    DATABASE_URL = $app.INVENTORY_DATABASE_URL
    RABBITMQ_URL = $app.RABBITMQ_URL
}

Create-Secret "notification-secret" @{
    RABBITMQ_URL = $app.RABBITMQ_URL
}

Write-Host "All Kubernetes Secrets created successfully."
```