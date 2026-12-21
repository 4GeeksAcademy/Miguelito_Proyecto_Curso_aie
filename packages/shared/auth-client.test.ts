import { afterEach, beforeEach, expect, jest, test } from '@jest/globals';
import { createAuthClient } from './auth-client';
import { createBrowser } from './auth-test-support';
import { getToken } from './http-client';

const client = createAuthClient('https://api.example.com');
const registration = { email: 'patient@example.com', password: 'password' };

beforeEach(() => {
  createBrowser();
});

afterEach(() => {
  Reflect.deleteProperty(globalThis, 'window');
  jest.restoreAllMocks();
});

test('login stores the access token returned for valid credentials', async () => {
  const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(
    Response.json({ access_token: 'session-token' }),
  );

  await client.login(registration.email, registration.password);

  expect(getToken()).toBe('session-token');
  expect(String(fetchMock.mock.calls[0][0])).toBe('https://api.example.com/auth/login');
  expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual(registration);
});

test('login rejects incorrect credentials without saving a token', async () => {
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 401 }));

  await expect(client.login(registration.email, 'wrong')).rejects.toThrow('Correo electrónico o contraseña incorrectos.');
  expect(getToken()).toBeNull();
});

test.each([{}, { access_token: '' }, { access_token: 7 }])(
  'login rejects an invalid token response: %j', async (body) => {
    jest.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json(body));

    await expect(client.login(registration.email, registration.password)).rejects.toThrow('La respuesta de acceso no es válida.');
    expect(getToken()).toBeNull();
  },
);

test('registration creates an account and then signs in', async () => {
  const fetchMock = jest.spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(Response.json({ id: 1 }, { status: 201 }))
    .mockResolvedValueOnce(Response.json({ access_token: 'new-token' }));

  await client.register(registration);

  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(String(fetchMock.mock.calls[0][0])).toBe('https://api.example.com/users');
  expect(getToken()).toBe('new-token');
});

test('registration reports duplicate accounts without attempting login', async () => {
  const fetchMock = jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 409 }));

  await expect(client.register(registration)).rejects.toThrow('Ya existe una cuenta con ese correo electrónico.');
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test('registration translates and deduplicates invalid fields', async () => {
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json({
    detail: [{ loc: ['body', 'email'] }, { loc: ['body', 'email'] }, { loc: ['body', 'password'] }],
  }, { status: 422 }));

  await expect(client.register(registration)).rejects.toThrow('Revisa los siguientes campos: correo electrónico, contraseña.');
});

test('registration reports account creation even when subsequent login fails', async () => {
  jest.spyOn(globalThis, 'fetch')
    .mockResolvedValueOnce(Response.json({ id: 1 }, { status: 201 }))
    .mockResolvedValueOnce(new Response(null, { status: 401 }));

  await expect(client.register(registration)).rejects.toThrow('Tu cuenta se creó, pero no pudimos iniciar sesión.');
});

test('session validation succeeds when a saved token is accepted', async () => {
  createBrowser('session-token');
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(Response.json({ email: registration.email }));

  await expect(client.hasValidSession()).resolves.toBe(true);
});

test('session validation does not call the API when the token is missing', async () => {
  const fetchMock = jest.spyOn(globalThis, 'fetch');

  await expect(client.hasValidSession()).resolves.toBe(false);
  expect(fetchMock).not.toHaveBeenCalled();
});

test('session validation clears an unauthorized session without redirecting', async () => {
  const browser = createBrowser('expired-token');
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 401 }));

  await expect(client.hasValidSession()).resolves.toBe(false);
  expect(getToken()).toBeNull();
  expect(browser.assign).not.toHaveBeenCalled();
});

test('session validation reports server errors', async () => {
  createBrowser('session-token');
  jest.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(null, { status: 500 }));

  await expect(client.hasValidSession()).rejects.toThrow('No se pudo comprobar tu sesión.');
});