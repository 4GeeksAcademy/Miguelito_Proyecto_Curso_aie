const nextJest = require("next/jest");

const createJestConfig = nextJest({ dir: "./" });

module.exports = createJestConfig({
  coverageProvider: "v8",
  testEnvironment: "node",
  collectCoverageFrom: ["lib/candidate-api.ts"],
  testMatch: ["<rootDir>/__tests__/**/*.test.ts"],
});