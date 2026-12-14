const TOKEN_KEY = 'healthcore_token';

export function getToken(): string | null {
  return typeof window === 'undefined' ? null : window.localStorage.getItem(TOKEN_KEY);
}

export function saveToken(token: string): void {
  if (typeof window !== 'undefined') window.localStorage.setItem(TOKEN_KEY, token);
}

export function logout(): void {
  if (typeof window !== 'undefined') window.localStorage.removeItem(TOKEN_KEY);
}

export type ApiRequestOptions = RequestInit & {
  protected?: boolean;
  redirectOnUnauthorized?: boolean;
};

export function createApiClient(baseUrl: string) {
  const base = new URL(baseUrl.endsWith('/') ? baseUrl : `${baseUrl}/`);

  return async function apiRequest(path: string, options: ApiRequestOptions = {}): Promise<Response> {
    const url = new URL(path.replace(/^\/+/, ''), base);
    if (url.origin !== base.origin) throw new Error('API requests must use the configured origin.');

    const { protected: requiresAuth = true, redirectOnUnauthorized = true, ...init } = options;
    const headers = new Headers(init.headers);
    const token = requiresAuth ? getToken() : null;
    if (token) headers.set('Authorization', `Bearer ${token}`);

    const response = await fetch(url, { ...init, headers });
    if (response.status === 401 && requiresAuth && typeof window !== 'undefined') {
      logout();
      if (redirectOnUnauthorized && window.location.pathname !== '/login') window.location.assign('/login');
    }
    return response;
  };
}