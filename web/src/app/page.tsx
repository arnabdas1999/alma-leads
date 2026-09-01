import { LeadForm } from "@/components/lead-form";

export default function HomePage() {
  return (
    <main className="flex flex-1 items-center justify-center px-6 py-16">
      <div className="w-full max-w-[560px]">
        <div className="mb-8 flex flex-col gap-2 text-center">
          <h1 className="text-2xl font-semibold text-ink">Tell us about your case</h1>
          <p className="text-base text-ink-soft">
            Share a few details and your resume — an attorney will review it and reach out.
          </p>
        </div>
        <LeadForm />
      </div>
    </main>
  );
}
