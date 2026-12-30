// Infraestructura de ai_chat en Azure. Se despliega dentro de un resource group
// que ya existe; ver docs/azure-infrastructure.md.
targetScope = 'resourceGroup'

@description('Región de todos los recursos.')
param location string = resourceGroup().location

@description('Prefijo de los nombres de los recursos.')
@minLength(3)
@maxLength(16)
param namePrefix string = 'ai-chat'

@description('Repositorio de las imágenes publicadas por la CI (públicas, sin credenciales).')
param imageRepository string = 'ghcr.io/ismaeldlg/ai_chat'

@description('Etiqueta de las imágenes: el SHA completo de un commit de master.')
@minLength(40)
@maxLength(40)
param imageTag string

@description('Red desde la que el ingress de Container Apps llega a nginx. Rango reservado de la plataforma, pendiente de verificar en el primer despliegue.')
param trustedProxyCidr string = '100.100.0.0/17'

param dbAdminUser string = 'chatadmin'

@secure()
@minLength(24)
param dbAdminPassword string

param dbName string = 'ai_chat'

param llmBaseUrl string
param llmModel string

@allowed(['max_tokens', 'max_completion_tokens'])
param llmMaxTokensParam string = 'max_tokens'

@secure()
@minLength(1)
param llmApiKey string

@minLength(1)
param githubClientId string

@secure()
@minLength(1)
param githubClientSecret string

@description('ID numérico de la única cuenta de GitHub autorizada.')
@minLength(1)
param githubAuthorizedUserId string

var tags = { project: 'ai-chat' }

// La URL se calcula a partir del entorno para no tener que desplegar dos veces
var appName = namePrefix
var appUrl = 'https://${appName}.${environment.properties.defaultDomain}'

// --- Logs ---
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: '${namePrefix}-logs'
  location: location
  tags: tags
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
    // Tope de ingesta: unos 4,5 GB al mes
    workspaceCapping: { dailyQuotaGb: json('0.15') }
  }
}

// --- Base de datos ---
resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  // El nombre forma parte de un dominio público: debe ser único en todo Azure
  name: '${namePrefix}-db-${uniqueString(resourceGroup().id)}'
  location: location
  tags: tags
  sku: { name: 'Standard_B1ms', tier: 'Burstable' }
  properties: {
    version: '16'
    administratorLogin: dbAdminUser
    administratorLoginPassword: dbAdminPassword
    storage: { storageSizeGB: 32, autoGrow: 'Disabled' }
    backup: { backupRetentionDays: 7, geoRedundantBackup: 'Disabled' }
    highAvailability: { mode: 'Disabled' }
    // Acceso público filtrado por el firewall. La red privada añadiría unos
    // 23 €/mes de balanceador e IPs (ver docs/azure-infrastructure.md)
    network: { publicNetworkAccess: 'Enabled' }
  }
}

resource database 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2024-08-01' = {
  parent: postgres
  name: dbName
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
}

// 0.0.0.0 es el valor especial que admite conexiones desde cualquier servicio de
// Azure (también de otros clientes): la barrera real son la contraseña y TLS.
resource allowAzure 'Microsoft.DBforPostgreSQL/flexibleServers/firewallRules@2024-08-01' = {
  parent: postgres
  name: 'allow-azure-services'
  properties: { startIpAddress: '0.0.0.0', endIpAddress: '0.0.0.0' }
  // PostgreSQL no admite dos operaciones de gestión a la vez
  dependsOn: [database]
}

// --- Aplicación ---
resource environment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: '${namePrefix}-env'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
    // Solo el perfil de consumo: sin cuota fija por entorno
    workloadProfiles: [{ name: 'Consumption', workloadProfileType: 'Consumption' }]
  }
}

// nginx y FastAPI van en la misma réplica y se hablan por localhost, así que el
// backend no es accesible desde fuera.
resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: appName
  location: location
  tags: tags
  dependsOn: [allowAzure]
  properties: {
    managedEnvironmentId: environment.id
    workloadProfileName: 'Consumption'
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8080
        transport: 'auto'
        // HTTP se redirige a HTTPS; el certificado lo gestiona Azure
        allowInsecure: false
      }
      secrets: [
        { name: 'db-password', value: dbAdminPassword }
        { name: 'llm-api-key', value: llmApiKey }
        { name: 'github-client-secret', value: githubClientSecret }
      ]
    }
    template: {
      containers: [
        {
          name: 'frontend'
          image: '${imageRepository}/frontend:${imageTag}'
          resources: { cpu: json('0.25'), memory: '0.5Gi' }
          env: [
            { name: 'API_UPSTREAM', value: 'http://127.0.0.1:8000' }
            { name: 'TRUSTED_PROXY_CIDR', value: trustedProxyCidr }
          ]
        }
        {
          name: 'backend'
          image: '${imageRepository}/backend:${imageTag}'
          resources: { cpu: json('0.25'), memory: '0.5Gi' }
          env: [
            { name: 'ENVIRONMENT', value: 'production' }
            { name: 'DB_HOST', value: postgres.properties.fullyQualifiedDomainName }
            { name: 'DB_NAME', value: dbName }
            { name: 'DB_USER', value: dbAdminUser }
            { name: 'DB_PASSWORD', secretRef: 'db-password' }
            { name: 'DB_SSL_VERIFY', value: 'true' }
            { name: 'LLM_BASE_URL', value: llmBaseUrl }
            { name: 'LLM_MODEL', value: llmModel }
            { name: 'LLM_MAX_TOKENS_PARAM', value: llmMaxTokensParam }
            { name: 'LLM_API_KEY', secretRef: 'llm-api-key' }
            { name: 'GITHUB_CLIENT_ID', value: githubClientId }
            { name: 'GITHUB_CLIENT_SECRET', secretRef: 'github-client-secret' }
            { name: 'GITHUB_AUTHORIZED_USER_ID', value: githubAuthorizedUserId }
            { name: 'GITHUB_CALLBACK_URL', value: '${appUrl}/api/auth/github/callback' }
            { name: 'FRONTEND_URL', value: appUrl }
            { name: 'CORS_ORIGINS', value: appUrl }
            { name: 'AUTH_COOKIE_SECURE', value: 'true' }
            { name: 'AUTH_COOKIE_SAMESITE', value: 'lax' }
            // Solo nginx, en la misma réplica, puede hablar con el backend
            { name: 'FORWARDED_ALLOW_IPS', value: '127.0.0.1' }
          ]
          probes: [
            {
              // Margen de unos 5 minutos para las migraciones del arranque
              type: 'Startup'
              httpGet: { path: '/health', port: 8000 }
              periodSeconds: 10
              failureThreshold: 30
            }
            {
              type: 'Readiness'
              httpGet: { path: '/health', port: 8000 }
              periodSeconds: 10
            }
            {
              type: 'Liveness'
              httpGet: { path: '/health', port: 8000 }
              periodSeconds: 30
            }
          ]
        }
      ]
      // Se apaga sin tráfico. Máximo una réplica: el tope de peticiones
      // simultáneas al LLM y los límites de nginx son por proceso
      scale: { minReplicas: 0, maxReplicas: 1 }
    }
  }
}

output appUrl string = appUrl
@description('URL que hay que registrar en la OAuth App de GitHub.')
output githubCallbackUrl string = '${appUrl}/api/auth/github/callback'
output dbHost string = postgres.properties.fullyQualifiedDomainName
