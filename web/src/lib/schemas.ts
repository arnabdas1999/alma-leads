import { z } from "zod";

export const ALLOWED_RESUME_EXTENSIONS = [".pdf", ".doc", ".docx"];
export const MAX_RESUME_BYTES = 5 * 1024 * 1024;

export const leadFormSchema = z.object({
  first_name: z.string().trim().min(1, "First name is required.").max(100),
  last_name: z.string().trim().min(1, "Last name is required.").max(100),
  email: z.string().trim().min(1, "Email is required.").email("Enter a valid email address."),
  resume: z.instanceof(File, { message: "Attach your resume." }),
  // Honeypot: never rendered visibly, so a real user's browser leaves it
  // untouched; a filled-in value flags the submission as automated.
  website: z.string().optional(),
});

export type LeadFormValues = z.infer<typeof leadFormSchema>;

export function resumeExtension(filename: string): string {
  const dot = filename.lastIndexOf(".");
  return dot === -1 ? "" : filename.slice(dot).toLowerCase();
}

export function formatMegabytes(bytes: number): string {
  return (bytes / (1024 * 1024)).toFixed(1);
}

/** Client-side pre-check mirroring the server's rules, so obviously-bad
 * files never make a round trip. The server is still the source of truth —
 * this only improves the error the user sees and when they see it. */
export function validateResumeFile(file: File): string | null {
  if (file.size > MAX_RESUME_BYTES) {
    return `That file is ${formatMegabytes(file.size)} MB. The limit is 5 MB.`;
  }
  const extension = resumeExtension(file.name);
  if (!ALLOWED_RESUME_EXTENSIONS.includes(extension)) {
    return "Upload a .pdf, .doc, or .docx file.";
  }
  return null;
}
