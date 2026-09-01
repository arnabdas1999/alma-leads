import { NextRequest } from "next/server";
import { proxyToApi } from "@/lib/api-server";

export async function GET(request: NextRequest) {
  return proxyToApi(request, `/api/v1/leads${request.nextUrl.search}`);
}
