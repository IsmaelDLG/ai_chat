// Operación de ai_chat: identidad para desplegar desde GitHub Actions y alertas.
// Va aparte de main.bicep porque no necesita secretos. Requiere que main.bicep ya
// esté desplegado; ver docs/azure-infrastructure.md.
targetScope = 'resourceGroup'

param location string = resourceGroup().location
param namePrefix string = 'ai-chat'

@description('Correo que recibe las alertas.')
@minLength(5)
param alertEmail string

@description('Identidad que presenta GitHub Actions: solo la rama master de este repositorio. Incluye los IDs numéricos del dueño y del repositorio (gh api repos/<dueño>/<repo>/actions/oidc/customization/sub).')
param githubSubject string = 'repo:IsmaelDLG@48798165/ai_chat@1343099641:ref:refs/heads/master'

var tags = { project: 'ai-chat' }

resource app 'Microsoft.App/containerApps@2024-03-01' existing = { name: namePrefix }
resource environment 'Microsoft.App/managedEnvironments@2024-03-01' existing = { name: '${namePrefix}-env' }
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' existing = { name: '${namePrefix}-logs' }
resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' existing = {
  name: '${namePrefix}-db-${uniqueString(resourceGroup().id)}'
}

// --- Despliegue desde GitHub Actions, sin contraseñas (OIDC) ---
resource deployer 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${namePrefix}-github'
  location: location
  tags: tags
}

resource githubMaster 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: deployer
  name: 'github-master'
  properties: {
    issuer: 'https://token.actions.githubusercontent.com'
    audiences: ['api://AzureADTokenExchange']
    subject: githubSubject
  }
}

// Container Apps Contributor, solo sobre esta aplicación
var appRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '358470bc-b998-42bd-ab17-a7e34c199c0f')
// Container Apps Operator: usar el entorno, sin poder modificarlo
var environmentRole = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'f3bd1b5c-91fa-40e7-afe7-0c11d331232c')

resource deployApp 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: app
  name: guid(app.id, deployer.id, appRole)
  properties: {
    roleDefinitionId: appRole
    principalId: deployer.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource useEnvironment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: environment
  name: guid(environment.id, deployer.id, environmentRole)
  properties: {
    roleDefinitionId: environmentRole
    principalId: deployer.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// --- Alertas ---
resource email 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: '${namePrefix}-email'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'ai-chat'
    enabled: true
    emailReceivers: [{ name: 'correo', emailAddress: alertEmail, useCommonAlertSchema: true }]
  }
}

var metricAlerts = [
  {
    name: 'errores-5xx'
    description: 'La aplicación ha devuelto más de 5 errores 5xx en 15 minutos.'
    target: app.id
    metric: 'Requests'
    aggregation: 'Total'
    operator: 'GreaterThan'
    threshold: 5
    dimensions: [{ name: 'statusCodeCategory', operator: 'Include', values: ['5xx'] }]
  }
  {
    name: 'reinicios'
    description: 'Un contenedor se ha reiniciado más de 2 veces: puede que no consiga arrancar.'
    target: app.id
    metric: 'RestartCount'
    aggregation: 'Maximum'
    operator: 'GreaterThan'
    threshold: 2
    dimensions: []
  }
  {
    name: 'bd-caida'
    description: 'PostgreSQL no responde.'
    target: postgres.id
    metric: 'is_db_alive'
    aggregation: 'Maximum'
    operator: 'LessThan'
    threshold: 1
    dimensions: []
  }
  {
    name: 'bd-disco'
    description: 'PostgreSQL usa más del 80 % del disco. Al llenarse pasa a solo lectura.'
    target: postgres.id
    metric: 'storage_percent'
    aggregation: 'Average'
    operator: 'GreaterThan'
    threshold: 80
    dimensions: []
  }
]

resource metricAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = [
  for alert in metricAlerts: {
    name: '${namePrefix}-${alert.name}'
    location: 'global'
    tags: tags
    properties: {
      description: alert.description
      severity: 1
      enabled: true
      scopes: [alert.target]
      evaluationFrequency: 'PT5M'
      windowSize: 'PT15M'
      autoMitigate: true
      criteria: {
        'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
        allOf: [
          {
            criterionType: 'StaticThresholdCriterion'
            name: alert.name
            metricName: alert.metric
            timeAggregation: alert.aggregation
            operator: alert.operator
            threshold: alert.threshold
            dimensions: alert.dimensions
          }
        ]
      }
      actions: [{ actionGroupId: email.id }]
    }
  }
]

// Los fallos del LLM en streaming llegan al navegador con estado 200, así que las
// métricas no los ven: se buscan en los logs.
resource logErrors 'Microsoft.Insights/scheduledQueryRules@2023-12-01' = {
  name: '${namePrefix}-errores-log'
  location: location
  tags: tags
  properties: {
    displayName: '${namePrefix}-errores-log'
    description: 'Más de 5 errores del backend en 15 minutos (cada respuesta fallida del LLM registra unos 3).'
    severity: 2
    enabled: true
    scopes: [logs.id]
    // Cada 15 minutos: es la frecuencia más barata
    evaluationFrequency: 'PT15M'
    windowSize: 'PT15M'
    autoMitigate: true
    criteria: {
      allOf: [
        {
          query: 'ContainerAppConsoleLogs_CL | where ContainerName_s == "backend" and Log_s has "\\"severity\\":\\"ERROR\\""'
          timeAggregation: 'Count'
          operator: 'GreaterThan'
          threshold: 5
          failingPeriods: { numberOfEvaluationPeriods: 1, minFailingPeriodsToAlert: 1 }
        }
      ]
    }
    actions: { actionGroups: [email.id] }
  }
}

@description('Valor de la variable AZURE_CLIENT_ID en GitHub Actions.')
output deployerClientId string = deployer.properties.clientId
