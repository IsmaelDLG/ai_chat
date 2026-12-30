<#
Despliega ai_chat en Azure. Pide los secretos por teclado, sin mostrarlos ni
guardarlos, y se los pasa a Bicep como variables de entorno de este proceso.
Con -SoloValidar comprueba la plantilla contra Azure sin crear nada.
#>
param(
    [string]$ResourceGroup = 'ai-chat-rg',
    [string]$LlmBaseUrl = 'https://openrouter.ai/api/v1',
    [string]$LlmModel = 'openrouter/free',
    [string]$ImageTag,
    [switch]$SoloValidar
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent

$az = (Get-Command az -ErrorAction SilentlyContinue).Source
if (-not $az) { $az = "$env:ProgramFiles\Microsoft SDKs\Azure\CLI2\wbin\az.cmd" }

function Read-Secret([string]$Texto) {
    $seguro = Read-Host $Texto -AsSecureString
    $valor = [Net.NetworkCredential]::new('', $seguro).Password.Trim()
    if (-not $valor) { throw "Falta un valor: $Texto" }
    return $valor
}

function New-DbPassword {
    $bytes = New-Object byte[] 24
    $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    # El prefijo asegura mayúscula, minúscula y número, como exige Azure
    return 'Aa1' + [BitConverter]::ToString($bytes).Replace('-', '').ToLower()
}

if (-not $ImageTag) {
    git -C $repo fetch --quiet origin master
    $ImageTag = git -C $repo rev-parse origin/master
}

# ID de GitHub autorizado: el mismo que en local
$linea = Select-String -Path "$repo\backend\.env" -Pattern '^GITHUB_AUTHORIZED_USER_ID=(\d+)' | Select-Object -First 1
if (-not $linea) { throw 'Falta GITHUB_AUTHORIZED_USER_ID en backend/.env' }

try {
    $env:IMAGE_TAG = $ImageTag
    $env:LLM_BASE_URL = $LlmBaseUrl
    $env:LLM_MODEL = $LlmModel
    $env:OAUTH_AUTHORIZED_USER_ID = $linea.Matches[0].Groups[1].Value
    # Se renueva en cada despliegue, a la vez en PostgreSQL y en la aplicación
    $env:DB_ADMIN_PASSWORD = New-DbPassword

    if ($SoloValidar) {
        $env:LLM_API_KEY = $env:OAUTH_CLIENT_ID = $env:OAUTH_CLIENT_SECRET = 'sin-valor'
        $accion = 'validate'
    }
    else {
        $env:LLM_API_KEY = Read-Secret 'Clave de API del LLM'
        $env:OAUTH_CLIENT_ID = (Read-Host 'Client ID de la OAuth App de GitHub').Trim()
        if (-not $env:OAUTH_CLIENT_ID) { throw 'Falta el Client ID' }
        $env:OAUTH_CLIENT_SECRET = Read-Secret 'Client secret de la OAuth App'
        $accion = 'create'
    }

    Write-Host "Imagen $ImageTag, modelo $LlmModel. La primera vez tarda varios minutos..."
    $consulta = 'properties.{estado:provisioningState, url:outputs.appUrl.value, callbackGitHub:outputs.githubCallbackUrl.value}'
    & $az deployment group $accion --resource-group $ResourceGroup --parameters "$PSScriptRoot\main.bicepparam" --query $consulta --output json
    if ($LASTEXITCODE -ne 0) { throw 'El despliegue ha fallado; el motivo aparece encima.' }
}
finally {
    'IMAGE_TAG', 'LLM_BASE_URL', 'LLM_MODEL', 'LLM_API_KEY', 'DB_ADMIN_PASSWORD',
    'OAUTH_CLIENT_ID', 'OAUTH_CLIENT_SECRET', 'OAUTH_AUTHORIZED_USER_ID' |
        ForEach-Object { Remove-Item "Env:$_" -ErrorAction SilentlyContinue }
}
