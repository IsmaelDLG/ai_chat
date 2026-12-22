// Respuesta de GET /api/auth/session (snake_case, tal cual la envía la API)
export interface SessionResponse {
  github_user_id: number;
  github_username: string;
  authorized: boolean;
}

export interface Session {
  githubUserId: number;
  githubUsername: string;
  authorized: boolean;
}
