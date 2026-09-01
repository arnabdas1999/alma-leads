"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { StatusPill } from "@/components/ui/status-pill";
import { ApiError, fetchJson } from "@/lib/api-client";
import type { LeadListItem, LeadListResponse, LeadState } from "@/lib/types";

const PAGE_SIZE = 20;

function formatDate(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export default function LeadsPage() {
  const [leads, setLeads] = useState<LeadListItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [stateFilter, setStateFilter] = useState<LeadState | "">("");
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({ limit: String(PAGE_SIZE), offset: String(offset) });
    if (stateFilter) params.set("state", stateFilter);

    fetchJson<LeadListResponse>(`/api/leads?${params.toString()}`)
      .then((data) => {
        if (!cancelled) {
          setLeads(data.items);
          setTotal(data.total);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof ApiError ? err.message : "Couldn't load leads.");
      });
    return () => {
      cancelled = true;
    };
  }, [stateFilter, offset]);

  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(null), 4000);
    return () => clearTimeout(timer);
  }, [toast]);

  async function markReachedOut(lead: LeadListItem) {
    if (!leads) return;
    const previous = leads;
    setUpdatingId(lead.id);
    setLeads(leads.map((l) => (l.id === lead.id ? { ...l, state: "REACHED_OUT" } : l)));

    try {
      await fetchJson(`/api/leads/${lead.id}/state`, {
        method: "PATCH",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ to_state: "REACHED_OUT" }),
      });
    } catch (err) {
      setLeads(previous);
      setToast(err instanceof ApiError ? err.message : "Couldn't update the lead. Try again.");
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <main className="px-8 py-8">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-xl font-semibold text-ink">Leads</h1>
        <select
          value={stateFilter}
          onChange={(event) => {
            // Reset to the first page: an offset left over from the
            // previous filter could point past the end of the new,
            // differently-sized result set.
            setStateFilter(event.target.value as LeadState | "");
            setOffset(0);
          }}
          className="rounded-md border border-line bg-surface px-3 py-2 text-sm text-ink"
        >
          <option value="">All states</option>
          <option value="PENDING">Pending</option>
          <option value="REACHED_OUT">Reached out</option>
        </select>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {!error && leads && leads.length === 0 && (
        <p className="text-sm text-ink-soft">No leads yet.</p>
      )}

      {leads && leads.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-line bg-surface shadow-card">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line text-xs font-medium uppercase tracking-wide text-ink-faint">
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Submitted</th>
                <th className="px-4 py-3">State</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {leads.map((lead) => (
                <tr key={lead.id} className="border-b border-line last:border-0">
                  <td className="px-4 py-3">
                    <Link
                      href={`/leads/${lead.id}`}
                      className="font-medium text-ink hover:text-brand"
                    >
                      {lead.first_name} {lead.last_name}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-ink-soft">{lead.email}</td>
                  <td className="px-4 py-3 text-ink-soft">{formatDate(lead.created_at)}</td>
                  <td className="px-4 py-3">
                    <StatusPill state={lead.state} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    {lead.state === "PENDING" && (
                      <Button
                        variant="secondary"
                        onClick={() => markReachedOut(lead)}
                        disabled={updatingId === lead.id}
                      >
                        {updatingId === lead.id ? "Updating…" : "Mark as reached out"}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {total > 0 && (
        <div className="mt-4 flex items-center justify-between text-sm text-ink-soft">
          <span>
            Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {total}
          </span>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
              disabled={offset === 0}
            >
              Previous
            </Button>
            <Button
              variant="secondary"
              onClick={() => setOffset((o) => o + PAGE_SIZE)}
              disabled={offset + PAGE_SIZE >= total}
            >
              Next
            </Button>
          </div>
        </div>
      )}

      {toast && (
        <div className="fixed bottom-6 right-6 rounded-md border border-red-200 bg-white px-4 py-3 text-sm text-red-700 shadow-card">
          {toast}
        </div>
      )}
    </main>
  );
}
