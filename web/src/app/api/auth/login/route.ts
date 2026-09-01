import { NextRequest } from "next/server";
import { proxyToApi } from "@/lib/api-server";

export async function POST(request: NextRequest) {
  const body = await request.text();
  return proxyToApi(request, "/api/v1/auth/login", {
    method: "POST",
    body,
    extraHeaders: { "content-type": "application/json" },
  });
}
