// All calls go to the backend URL from VITE_API_URL, with the app password header.
const BASE = (import.meta.env.VITE_API_URL || "http://localhost:7860").replace(/\/+$/, "");

export class ApiError extends Error {}

let password = localStorage.getItem("ira.password") || "";
export const getPassword = () => password;
export function setPassword(p: string) {
  password = p;
  if (p) localStorage.setItem("ira.password", p);
  else localStorage.removeItem("ira.password");
}

const WAKING = "Backend is waking up (free Space) – wait ~1 minute and try again.";

async function call(path: string, init: RequestInit = {}, raw = false): Promise<any> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { "X-App-Password": password, ...(init.body instanceof FormData ? {} : { "Content-Type": "application/json" }), ...(init.headers || {}) },
    });
  } catch {
    throw new ApiError(WAKING);
  }
  if ([502, 503, 504].includes(res.status)) throw new ApiError(WAKING);
  if (!res.ok) {
    let msg = `Backend error (${res.status})`;
    try {
      const j = await res.json();
      if (j.detail) msg = typeof j.detail === "string" ? j.detail : msg;
    } catch { /* not JSON */ }
    throw new ApiError(msg);
  }
  return raw ? res.blob() : res.json();
}

const post = (path: string, body: unknown, raw = false) =>
  call(path, { method: "POST", body: body instanceof FormData ? body : JSON.stringify(body) }, raw);

export const api = {
  health: () => call("/api/health"),
  login: (pw: string) => post("/api/login", { password: pw }),
  status: () => call("/api/status"),
  defaults: () => call("/api/defaults"),
  parseLinks: (lines: string[]) => post("/api/links/parse", { lines }),
  linksXlsx: (f: File) => { const d = new FormData(); d.append("file", f); return post("/api/links/xlsx", d); },
  paramsXlsx: (f: File) => { const d = new FormData(); d.append("file", f); return post("/api/parameters/xlsx", d); },
  createJob: (lines: string[], parameters: unknown, settings: unknown) => post("/api/jobs", { lines, parameters, settings }),
  job: (id: string) => call(`/api/jobs/${id}`),
  resume: (id: string) => post(`/api/jobs/${id}/resume`, {}),
  retryFailed: (id: string) => post(`/api/jobs/${id}/retry-failed`, {}),
  excel: (parameters: unknown, results: unknown) => post("/api/excel", { parameters, results }, true) as Promise<Blob>,
};
