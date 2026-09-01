import { NextRequest } from "next/server";
import { proxyToApi } from "@/lib/api-server";

export async function GET(request: NextRequest, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return proxyToApi(request, `/api/v1/leads/${id}/resume`);
}
