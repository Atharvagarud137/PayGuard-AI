const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim()

// Use the same-origin proxy by default. Vite forwards this path locally,
// while Vercel routes it through the server-side API-key proxy in production.
export const API_BASE_URL = (configuredApiBase || "/api/backend/api/v1").replace(/\/+$/, "")
