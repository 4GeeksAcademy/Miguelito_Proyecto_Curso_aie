import { jest } from '@jest/globals';

export function createBrowser(token?: string) {
  const values = new Map<string, string>();
  if (token) values.set('healthcore_token', token);
  const localStorage = {
    getItem: jest.fn((key: string) => values.get(key) ?? null),
    setItem: jest.fn((key: string, value: string) => { values.set(key, value); }),
    removeItem: jest.fn((key: string) => { values.delete(key); }),
  };
  const assign = jest.fn();
  Object.defineProperty(globalThis, 'window', {
    configurable: true,
    value: { localStorage, location: { pathname: '/', assign } },
  });
  return { localStorage, assign };
}