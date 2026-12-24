import { afterEach, beforeEach, expect, jest, test } from '@jest/globals';
import { createBrowser } from './auth-test-support';
import { createProfileClient } from './profile-client';

const client = createProfileClient('https://api.example.com');
const profile = { name: 'Ana', phone: null, address: null };

beforeEach(() => {
  createBrowser('session-token');
});

afterEach(() => {
  Reflect.deleteProperty(globalThis, 'window');
  jest.restoreAllMocks();
});

test('getCurrentUser returns the authenticated user and profile', async () => {
  const user = { email: 'patient@example.com', profile: { id: 1, user_id: 1, ...profile } };
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json(user));

  await expect(client.getCurrentUser()).resolves.toEqual(user);
});

test('getCurrentUser redirects and returns null when there is no session', async () => {
  const browser = createBrowser();
  const fetchMock = jest.spyOn(globalThis, 'fetch');

  await expect(client.getCurrentUser()).resolves.toBeNull();
  expect(browser.assign).toHaveBeenCalledWith('/login');
  expect(fetchMock).not.toHaveBeenCalled();
});

test('getCurrentUser reports server errors', async () => {
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 500 }));

  await expect(client.getCurrentUser()).rejects.toThrow('No se pudo cargar el perfil.');
});

test('updateProfile sends profile fields and reports success', async () => {
  const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json(profile));

  await expect(client.updateProfile(profile)).resolves.toBe(true);
  expect(String(fetchMock.mock.calls[0][0])).toBe('https://api.example.com/profiles/me');
  expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual(profile);
});

test.each([
  [404, 'No se encontró tu perfil.'],
  [422, 'Revisa los datos del perfil'],
  [500, 'No se pudo guardar el perfil.'],
])('updateProfile reports a %i response', async (status, message) => {
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status }));

  await expect(client.updateProfile(profile)).rejects.toThrow(message);
});

test('updateProfile returns false and redirects when authentication expires', async () => {
  const browser = createBrowser('expired-token');
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 401 }));

  await expect(client.updateProfile(profile)).resolves.toBe(false);
  expect(browser.assign).toHaveBeenCalledWith('/login');
});