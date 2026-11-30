// Node ≥25 ships a built-in localStorage that shadows jsdom's working one.
// Vitest's jsdom environment puts a usable Storage on `window`, so copy it.
if (typeof globalThis.localStorage?.getItem !== "function" && typeof window !== "undefined") {
  (globalThis as any).localStorage = window.localStorage;
  (globalThis as any).sessionStorage = window.sessionStorage;
}

import "@testing-library/jest-dom/vitest";
