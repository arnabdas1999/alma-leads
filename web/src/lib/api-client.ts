import type { ProblemDetail } from "@/lib/types";

export class ApiError extends Error {}

/** Browser-side fetch against our own same-origin /api/* route handlers
 * (never the FastAPI origin directly, except the public resume upload) so
 * the session cookie stays first-party. */
export async function fetchJson<T>(input: string, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init);
  if (!response.ok) {
    const problem = (await response.json().catch(() => null)) as ProblemDetail | null;
    throw new ApiError(problem?.detail ?? `Request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}
