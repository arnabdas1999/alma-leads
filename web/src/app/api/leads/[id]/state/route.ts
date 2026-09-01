import { NextRequest } from "next/server";
import { proxyToApi } from "@/lib/api-server";

export async function PATCH(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const body = await request.text();
  return proxyToApi(request, `/api/v1/leads/${id}/state`, {
    method: "PATCH",
    body,
    extraHeaders: { "content-type": "application/json" },
  });
}
