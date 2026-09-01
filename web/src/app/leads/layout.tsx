import Link from "next/link";

import { SignOutButton } from "@/components/sign-out-button";
import { getCurrentUser } from "@/lib/api-server";

export default async function LeadsLayout({ children }: { children: React.ReactNode }) {
  const user = await getCurrentUser();

  return (
    <div className="flex flex-1">
      <aside className="flex w-60 shrink-0 flex-col border-r border-line bg-surface px-5 py-6">
        <div className="mb-8 text-lg font-semibold text-ink">Alma Leads</div>
        <nav className="flex flex-1 flex-col gap-1">
          <Link
            href="/leads"
            className="rounded-md bg-brand-tint px-3 py-2 text-sm font-medium text-brand"
          >
            Leads
          </Link>
        </nav>
        <div className="mt-4 border-t border-line pt-4">
          {user && <p className="mb-2 truncate text-sm text-ink-soft">{user.full_name}</p>}
          <SignOutButton />
        </div>
      </aside>
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}
