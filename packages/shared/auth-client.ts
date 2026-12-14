import { createApiClient, getToken, saveToken } from './http-client';

export type Registration = {
  email: string;
  password: string;
  name?: string;
  phone?: string;
  address?: string;
};

type ValidationError = { loc?: unknown[] };

async function registrationError(response: Response): Promise<string> {
  if (response.status === 409) return 'Ya existe una cuenta con ese correo electrónico.';
  if (response.status === 422) {
    const body = await response.json().catch(() => null) as { detail?: unknown } | null;
    if (Array.isArray(body?.detail)) {
      const labels: Record<string, string> = {
        email: 'correo electrónico', password: 'contraseña', name: 'nombre',
        phone: 'teléfono', address: 'dirección',
      };
      const fields = (body.detail as ValidationError[])
        .map((error) => String(error.loc?.[error.loc.length - 1] ?? ''))
        .filter((field) => field in labels)
        .map((field) => labels[field]);
      if (fields.length) return `Revisa los siguientes campos: ${[...new Set(fields)].join(', ')}.`;
    }
    return 'Revisa los datos introducidos e inténtalo de nuevo.';
  }
  return 'No se pudo crear la cuenta. Inténtalo de nuevo.';
}

export function createAuthClient(baseUrl: string) {
  const request = createApiClient(baseUrl);

  async function login(email: string, password: string): Promise<void> {
    const response = await request('/auth/login', {
      method: 'POST', protected: false, redirectOnUnauthorized: false,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    });
    if (response.status === 401) throw new Error('Correo electrónico o contraseña incorrectos.');
    if (!response.ok) throw new Error('No se pudo iniciar sesión. Inténtalo de nuevo.');
    const data: unknown = await response.json();
    if (!data || typeof data !== 'object' || !('access_token' in data) ||
        typeof data.access_token !== 'string' || !data.access_token) {
      throw new Error('La respuesta de acceso no es válida. Inténtalo de nuevo.');
    }
    saveToken(data.access_token);
  }

  async function register(data: Registration): Promise<void> {
    const response = await request('/users', {
      method: 'POST', protected: false, redirectOnUnauthorized: false,
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
    });
    if (!response.ok) throw new Error(await registrationError(response));
    try {
      await login(data.email, data.password);
    } catch {
      throw new Error('Tu cuenta se creó, pero no pudimos iniciar sesión. Accede con tus credenciales.');
    }
  }

  async function hasValidSession(): Promise<boolean> {
    if (!getToken()) return false;
    const response = await request('/auth/me', { redirectOnUnauthorized: false, cache: 'no-store' });
    if (response.status === 401) return false;
    if (!response.ok) throw new Error('No se pudo comprobar tu sesión. Inténtalo de nuevo.');
    return true;
  }

  return { login, register, hasValidSession };
}