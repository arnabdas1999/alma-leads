"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { StatusPill } from "@/components/ui/status-pill";
import { ApiError, fetchJson } from "@/lib/api-client";
import type { LeadDetail } from "@/lib/types";

function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function transitionLabel(fromState: string | null, toState: string): string {
  if (fromState === null) return "Submitted";
  return `${fromState} → ${toState}`;
}

export default function LeadDetailPage() {
  const params = useParams<{ id: string }>();
  const [lead, setLead] = useState<LeadDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchJson<LeadDetail>(`/api/leads/${params.id}`)
      .then((data) => {
        if (!cancelled) setLead(data);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof ApiError ? err.message : "Couldn't load this lead.");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [params.id]);

  async function markReachedOut() {
    if (!lead) return;
    setUpdating(true);
    setActionError(null);
    try {
      const updated = await fetchJson<LeadDetail>(`/api/leads/${lead.id}/state`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ to_state: "REACHED_OUT" }),
      });
      setLead(updated);
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Couldn't update the lead.");
    } finally {
      setUpdating(false);
    }
  }

  if (error) {
    return (
      <main className="px-8 py-8">
        <p className="text-sm text-red-600">{error}</p>
      </main>
    );
  }

  if (!lead) {
    return (
      <main className="px-8 py-8">
        <p className="text-sm text-ink-soft">Loading…</p>
      </main>
    );
  }

  return (
    <main className="px-8 py-8">
      <Link href="/leads" className="text-sm text-ink-soft hover:text-ink">
        ← Back to leads
      </Link>

      <div className="mt-4 flex items-start justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">
            {lead.first_name} {lead.last_name}
          </h1>
          <p className="mt-1 text-sm text-ink-soft">{lead.email}</p>
        </div>
        <StatusPill state={lead.state} />
      </div>

      <div className="mt-6 grid gap-6 md:grid-cols-2">
        <Card className="p-5">
          <h2 className="mb-3 text-sm font-medium text-ink">Resume</h2>
          <a
            href={`/api/leads/${lead.id}/resume`}
            className="text-sm font-medium text-brand hover:text-brand-hover"
          >
            {lead.resume_filename}
          </a>
          <p className="mt-1 text-xs text-ink-faint">
            {(lead.resume_size_bytes / 1024).toFixed(0)} KB · {lead.resume_content_type}
          </p>

          {lead.state === "PENDING" && (
            <div className="mt-5 border-t border-line pt-4">
              <Button onClick={markReachedOut} disabled={updating}>
                {updating ? "Updating…" : "Mark as reached out"}
              </Button>
              {actionError && <p className="mt-2 text-xs text-red-600">{actionError}</p>}
            </div>
          )}
        </Card>

        <Card className="p-5">
          <h2 className="mb-4 text-sm font-medium text-ink">History</h2>
          <ol className="flex flex-col gap-4">
            {lead.transitions.map((transition) => (
              <li key={transition.id} className="flex gap-3">
                <div className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-brand" />
                <div>
                  <p className="text-sm text-ink">
                    {transitionLabel(transition.from_state, transition.to_state)}
                  </p>
                  <p className="text-xs text-ink-faint">{formatDateTime(transition.created_at)}</p>
                  {transition.note && (
                    <p className="mt-1 text-sm text-ink-soft">&ldquo;{transition.note}&rdquo;</p>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </main>
  );
}
