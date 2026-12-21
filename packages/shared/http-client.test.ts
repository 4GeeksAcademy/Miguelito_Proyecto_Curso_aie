import { afterEach, expect, jest, test } from '@jest/globals';
import { createApiClient, getToken, logout, saveToken } from './http-client';
import { createBrowser } from './auth-test-support';

afterEach(() => {
  Reflect.deleteProperty(globalThis, 'window');
  jest.restoreAllMocks();
});

test('stores, reads and removes the session token in the browser', () => {
  const localStorage = {
    getItem: jest.fn().mockReturnValue('session-token'),
    setItem: jest.fn(),
    removeItem: jest.fn(),
  };
  Object.defineProperty(globalThis, 'window', { configurable: true, value: { localStorage } });

  saveToken('session-token');
  expect(getToken()).toBe('session-token');
  logout();

  expect(localStorage.setItem).toHaveBeenCalledWith('healthcore_token', 'session-token');
  expect(localStorage.getItem).toHaveBeenCalledWith('healthcore_token');
  expect(localStorage.removeItem).toHaveBeenCalledWith('healthcore_token');
});

test('token operations are safe when the browser is unavailable', () => {
  expect(getToken()).toBeNull();
  expect(() => saveToken('session-token')).not.toThrow();
  expect(() => logout()).not.toThrow();
});

test('protected requests send the saved bearer token to the configured origin', async () => {
  createBrowser('session-token');
  const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 200 }));

  const response = await createApiClient('https://api.example.com/base')('/auth/me');

  expect(response.status).toBe(200);
  expect(String(fetchMock.mock.calls[0][0])).toBe('https://api.example.com/base/auth/me');
  expect((fetchMock.mock.calls[0][1]?.headers as Headers).get('Authorization')).toBe('Bearer session-token');
});

test('public requests do not send the saved token', async () => {
  createBrowser('session-token');
  const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('{}', { status: 200 }));

  await createApiClient('https://api.example.com')('/auth/login', { protected: false });

  expect((fetchMock.mock.calls[0][1]?.headers as Headers).has('Authorization')).toBe(false);
});

test('requests to another origin are rejected without sending a token', async () => {
  createBrowser('session-token');
  const fetchMock = jest.spyOn(globalThis, 'fetch');

  await expect(createApiClient('https://api.example.com')('https://other.example.com')).rejects.toThrow(
    'API requests must use the configured origin.',
  );
  expect(fetchMock).not.toHaveBeenCalled();
});

test('unauthorized protected requests clear the token and redirect to login', async () => {
  const browser = createBrowser('session-token');
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 401 }));

  await createApiClient('https://api.example.com')('/auth/me');

  expect(getToken()).toBeNull();
  expect(browser.assign).toHaveBeenCalledWith('/login');
});

test('unauthorized public requests preserve the session and do not redirect', async () => {
  const browser = createBrowser('session-token');
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 401 }));

  await createApiClient('https://api.example.com')('/auth/login', { protected: false });

  expect(getToken()).toBe('session-token');
  expect(browser.assign).not.toHaveBeenCalled();
});

test('network errors from protected requests propagate to the caller', async () => {
  createBrowser('session-token');
  jest.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('network unavailable'));

  await expect(createApiClient('https://api.example.com')('/auth/me')).rejects.toThrow('network unavailable');
});