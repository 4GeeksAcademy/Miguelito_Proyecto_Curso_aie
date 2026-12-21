import { afterEach, expect, jest, test } from "@jest/globals";
import { getAllCandidates, getCandidateById, getCandidateNotes, saveCandidate } from "../lib/candidate-api";

afterEach(() => {
  jest.restoreAllMocks();
});

test("getAllCandidates collects every page of candidates", async () => {
  const fetchMock = jest.spyOn(globalThis, "fetch")
    .mockResolvedValueOnce(Response.json({ data: [{ id: "first" }], total: 2 }))
    .mockResolvedValueOnce(Response.json({ data: [{ id: "second" }], total: 2 }));

  await expect(getAllCandidates()).resolves.toEqual([{ id: "first" }, { id: "second" }]);
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(new URL(String(fetchMock.mock.calls[1][0])).searchParams.get("page")).toBe("2");
});

test("getAllCandidates rejects malformed API data", async () => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ data: null, total: 1 }));

  await expect(getAllCandidates()).rejects.toThrow("No se pudo cargar la lista de candidaturas.");
});

test("getAllCandidates stops when a page is empty", async () => {
  const fetchMock = jest.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ data: [], total: 10 }));

  await expect(getAllCandidates()).resolves.toEqual([]);
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

test("getCandidateById encodes the identifier and returns the candidate", async () => {
  const candidate = { id: "candidate/1", full_name: "Ana" };
  const fetchMock = jest.spyOn(globalThis, "fetch").mockResolvedValue(Response.json(candidate));

  await expect(getCandidateById("candidate/1")).resolves.toEqual(candidate);
  expect(String(fetchMock.mock.calls[0][0])).toContain("records/candidate%2F1");
});

test("getCandidateById returns null for a missing candidate", async () => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 404 }));

  await expect(getCandidateById("missing")).resolves.toBeNull();
});

test("getCandidateById reports server errors using the provided message", async () => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 503 }));

  await expect(getCandidateById("candidate", (status) => `Error ${status}`)).rejects.toThrow("Error 503");
});

test("getCandidateNotes returns the notes for a candidate", async () => {
  const notes = [{ id: "note-1", content: "Entrevista" }];
  jest.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ data: notes }));

  await expect(getCandidateNotes("candidate")).resolves.toEqual(notes);
});

test.each([
  Response.json({ data: null }),
  new Response(null, { status: 500 }),
])("getCandidateNotes rejects invalid or unsuccessful responses", async (response) => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(response);

  await expect(getCandidateNotes("candidate")).rejects.toThrow("No se pudieron cargar las notas.");
});

const candidatePayload = {
  full_name: "Ana",
  email: "ana@example.com",
  phone: "123",
  position: "Engineer",
  linkedin_url: null,
  cv_url: null,
};

test("saveCandidate creates a candidate and returns its identifier", async () => {
  const fetchMock = jest.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({ id: "new-id" }, { status: 201 }));

  await expect(saveCandidate("https://tracker.example.com/api", "create", undefined, candidatePayload))
    .resolves.toEqual({ id: "new-id" });
  expect(fetchMock.mock.calls[0][1]?.method).toBe("POST");
  expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual(candidatePayload);
});

test("saveCandidate updates an encoded identifier without requiring a response body", async () => {
  const fetchMock = jest.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 204 }));

  await expect(saveCandidate("https://tracker.example.com/api", "edit", "a/b", candidatePayload)).resolves.toEqual({});
  expect(String(fetchMock.mock.calls[0][0])).toContain("records/a%2Fb");
  expect(fetchMock.mock.calls[0][1]?.method).toBe("PUT");
});

test("saveCandidate tolerates an invalid JSON body after successful creation", async () => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(new Response("invalid-json", { status: 201 }));

  await expect(saveCandidate("https://tracker.example.com/api", "create", undefined, candidatePayload)).resolves.toEqual({});
});

test("saveCandidate reports a failed API request", async () => {
  jest.spyOn(globalThis, "fetch").mockResolvedValue(new Response(null, { status: 500 }));

  await expect(saveCandidate("https://tracker.example.com/api", "create", undefined, candidatePayload))
    .rejects.toThrow("No se pudo guardar la candidatura.");
});