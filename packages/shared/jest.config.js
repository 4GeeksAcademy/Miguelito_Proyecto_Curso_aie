module.exports = {
  testEnvironment: 'node',
  transform: {
    '^.+\\.tsx?$': ['ts-jest', {
      tsconfig: {
        target: 'ES2020',
        module: 'CommonJS',
        lib: ['ES2020', 'DOM'],
        esModuleInterop: true,
        strict: true,
        types: ['jest', 'node'],
      },
    }],
  },
  collectCoverageFrom: ['auth-client.ts', 'http-client.ts', 'profile-client.ts'],
};