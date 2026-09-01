"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { leadFormSchema, LeadFormValues, validateResumeFile } from "@/lib/schemas";
import type { ProblemDetail } from "@/lib/types";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export function LeadForm() {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const {
    register,
    handleSubmit,
    setValue,
    setError,
    clearErrors,
    watch,
    formState: { errors },
  } = useForm<LeadFormValues>({
    resolver: zodResolver(leadFormSchema),
  });

  const resumeFile = watch("resume");

  function handleFile(file: File | undefined) {
    if (!file) return;
    setValue("resume", file, { shouldValidate: true });
    const clientError = validateResumeFile(file);
    if (clientError) {
      setError("resume", { message: clientError });
    } else {
      clearErrors("resume");
    }
  }

  async function onSubmit(values: LeadFormValues) {
    setFormError(null);
    setSubmitting(true);

    const clientFileError = validateResumeFile(values.resume);
    if (clientFileError) {
      setError("resume", { message: clientFileError });
      setSubmitting(false);
      return;
    }

    const body = new FormData();
    body.set("first_name", values.first_name);
    body.set("last_name", values.last_name);
    body.set("email", values.email);
    body.set("website", values.website ?? "");
    body.set("resume", values.resume);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/leads`, {
        method: "POST",
        body,
      });

      if (response.ok) {
        router.push("/thank-you");
        return;
      }

      const problem = (await response.json().catch(() => null)) as ProblemDetail | null;
      const message = problem?.detail ?? "Something went wrong. Please try again.";
      applyServerError(message);
    } catch {
      setFormError("Couldn't reach the server. Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  function applyServerError(message: string) {
    const lower = message.toLowerCase();
    if (lower.includes("file") || lower.includes(" mb") || lower.includes("extension")) {
      setError("resume", { message });
    } else if (lower.includes("first name")) {
      setError("first_name", { message });
    } else if (lower.includes("last name")) {
      setError("last_name", { message });
    } else if (lower.includes("email")) {
      setError("email", { message });
    } else {
      setFormError(message);
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="flex flex-col gap-5">
      {formError && (
        <div className="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {formError}
        </div>
      )}

      <Input
        label="First name"
        autoComplete="given-name"
        error={errors.first_name?.message}
        {...register("first_name")}
      />
      <Input
        label="Last name"
        autoComplete="family-name"
        error={errors.last_name?.message}
        {...register("last_name")}
      />
      <Input
        label="Email"
        type="email"
        autoComplete="email"
        error={errors.email?.message}
        {...register("email")}
      />

      {/* Honeypot: hidden from real users via CSS, left blank by them.
          Bots that fill every field trip it. */}
      <div className="absolute -left-[9999px]" aria-hidden="true">
        <label htmlFor="website">Website</label>
        <input
          id="website"
          type="text"
          tabIndex={-1}
          autoComplete="off"
          {...register("website")}
        />
      </div>

      <div className="flex flex-col gap-1.5">
        <span className="text-sm font-medium text-ink">Resume</span>
        <div
          onDragOver={(event) => {
            event.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragActive(false);
            handleFile(event.dataTransfer.files?.[0]);
          }}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === " ") fileInputRef.current?.click();
          }}
          className={`flex cursor-pointer flex-col items-center gap-1 rounded-md border border-dashed px-4 py-8 text-center transition-colors ${
            dragActive ? "border-brand bg-brand-tint" : "border-line bg-canvas"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.doc,.docx"
            className="hidden"
            onChange={(event) => handleFile(event.target.files?.[0])}
          />
          {resumeFile ? (
            <p className="text-sm text-ink">{resumeFile.name}</p>
          ) : (
            <>
              <p className="text-sm text-ink">Drag and drop your resume here</p>
              <p className="text-xs text-ink-faint">or click to browse — .pdf, .doc, .docx, up to 5 MB</p>
            </>
          )}
        </div>
        {errors.resume && <p className="text-xs text-red-600">{errors.resume.message}</p>}
      </div>

      <Button type="submit" disabled={submitting} className="mt-2 w-full">
        {submitting ? "Submitting…" : "Submit"}
      </Button>
    </form>
  );
}
