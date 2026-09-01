import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

import type { User } from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const FORWARDED_RESPONSE_HEADERS = ["content-type", "content-disposition"];

type ProxyOptions = {
  method?: string;
  body?: BodyInit | null;
  extraHeaders?: Record<string, string>;
};

/**
 * Forwards a Next.js route handler request to the FastAPI backend, carrying
 * the browser's cookie along and relaying any Set-Cookie back. Route
 * handlers are the only thing that ever talks to the API on the server side
 * — the browser only ever calls same-origin /api/* paths (except the resume
 * upload, which posts directly to the API per the brief) — so the session
 * cookie is always first-party to the Next.js origin.
 */
export async function proxyToApi(
  request: NextRequest,
  path: string,
  options: ProxyOptions = {}
): Promise<NextResponse> {
  const headers: Record<string, string> = {
    cookie: request.headers.get("cookie") ?? "",
    ...options.extraHeaders,
  };

  const apiResponse = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method ?? request.method,
    headers,
    body: options.body,
    redirect: "manual",
    cache: "no-store",
  });

  // The Fetch spec forbids a body on 204/205/304 responses — the Response
  // constructor throws "Invalid response status code" if one is passed even
  // as an empty buffer, so a null-body status (e.g. our 204 logout) must
  // get an explicit null.
  const NULL_BODY_STATUSES = new Set([204, 205, 304]);
  const responseBody = NULL_BODY_STATUSES.has(apiResponse.status)
    ? null
    : await apiResponse.arrayBuffer();
  const response = new NextResponse(responseBody, { status: apiResponse.status });

  for (const headerName of FORWARDED_RESPONSE_HEADERS) {
    const value = apiResponse.headers.get(headerName);
    if (value) response.headers.set(headerName, value);
  }

  for (const cookie of apiResponse.headers.getSetCookie()) {
    response.headers.append("set-cookie", cookie);
  }

  return response;
}

/** Server Component helper — fetches the current user directly from the
 * API using the incoming request's cookies. Returns null if not signed in
 * or the session is invalid/expired. */
export async function getCurrentUser(): Promise<User | null> {
  const cookieStore = await cookies();
  const response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { cookie: cookieStore.toString() },
    cache: "no-store",
  });
  if (!response.ok) return null;
  return response.json();
}
