using './main.bicep'

// Los valores se leen de variables de entorno para no guardar secretos en el
// repositorio. Si falta alguna, el despliegue falla antes de crear nada.
param imageTag = readEnvironmentVariable('IMAGE_TAG')
param dbAdminPassword = readEnvironmentVariable('DB_ADMIN_PASSWORD')
param llmBaseUrl = readEnvironmentVariable('LLM_BASE_URL')
param llmModel = readEnvironmentVariable('LLM_MODEL')
param llmMaxTokensParam = readEnvironmentVariable('LLM_MAX_TOKENS_PARAM', 'max_tokens')
param llmApiKey = readEnvironmentVariable('LLM_API_KEY')
// GitHub Actions no admite variables que empiecen por GITHUB_
param githubClientId = readEnvironmentVariable('OAUTH_CLIENT_ID')
param githubClientSecret = readEnvironmentVariable('OAUTH_CLIENT_SECRET')
param githubAuthorizedUserId = readEnvironmentVariable('OAUTH_AUTHORIZED_USER_ID')
