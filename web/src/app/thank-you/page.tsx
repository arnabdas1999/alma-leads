import Link from "next/link";

export default function ThankYouPage() {
  return (
    <main className="flex flex-1 items-center justify-center px-6 py-16">
      <div className="w-full max-w-[560px] text-center">
        <h1 className="text-2xl font-semibold text-ink">Thanks — we&apos;ve got it</h1>
        <p className="mt-2 text-base text-ink-soft">
          We&apos;ve received your submission. A confirmation email is on its way, and an
          attorney will reach out soon.
        </p>
        <Link
          href="/"
          className="mt-6 inline-block text-sm font-medium text-brand hover:text-brand-hover"
        >
          Back to the form
        </Link>
      </div>
    </main>
  );
}
