import { createApiClient, getToken } from './http-client';

export type ProfileFields = {
  name: string | null;
  phone: string | null;
  address: string | null;
};

export type CurrentUser = {
  email: string;
  profile: (ProfileFields & { id: number; user_id: number }) | null;
};

export function createProfileClient(baseUrl: string) {
  const request = createApiClient(baseUrl);

  async function send(path: string, options?: RequestInit): Promise<Response | null> {
    if (!getToken()) {
      if (typeof window !== 'undefined') window.location.assign('/login');
      return null;
    }
    const response = await request(path, { ...options, cache: 'no-store' });
    return response.status === 401 ? null : response;
  }

  async function getCurrentUser(): Promise<CurrentUser | null> {
    const response = await send('/auth/me');
    if (!response) return null;
    if (!response.ok) throw new Error('No se pudo cargar el perfil. Inténtalo de nuevo.');
    return await response.json() as CurrentUser;
  }

  async function updateProfile(fields: ProfileFields): Promise<boolean> {
    const response = await send('/profiles/me', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(fields),
    });
    if (!response) return false;
    if (response.status === 404) throw new Error('No se encontró tu perfil. Contacta con el administrador.');
    if (response.status === 422) throw new Error('Revisa los datos del perfil e inténtalo de nuevo.');
    if (!response.ok) throw new Error('No se pudo guardar el perfil. Inténtalo de nuevo.');
    return true;
  }

  return { getCurrentUser, updateProfile };
}