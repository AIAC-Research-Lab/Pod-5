"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { FileUp, Send, Trash2, UploadCloud } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useAuth } from "@/modules/auth";
import { ApiError } from "@/shared/api-client";
import { APP_ROUTES } from "@/shared/constants/routes";
import { claimsService } from "../../services/claims.service";

const ALLOWED_EXTENSIONS = [".pdf", ".png", ".jpg", ".jpeg", ".webp"];
const MAX_FILE_SIZE_BYTES = 15 * 1024 * 1024;

function isAllowedFile(file: File): boolean {
  const lower = file.name.toLowerCase();
  return ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export function ClaimSubmitPage(): React.ReactElement {
  const { user } = useAuth();
  const router = useRouter();
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const [files, setFiles] = React.useState<File[]>([]);
  const [formNotes, setFormNotes] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  const addFiles = (incoming: FileList | null): void => {
    if (!incoming) return;
    setError(null);
    const valid: File[] = [];
    for (const file of Array.from(incoming)) {
      if (!isAllowedFile(file)) {
        setError(
          `Unsupported file type: ${file.name}. Allowed: PDF, PNG, JPG, WEBP.`,
        );
        continue;
      }
      if (file.size > MAX_FILE_SIZE_BYTES) {
        setError(`File ${file.name} exceeds 15 MB limit.`);
        continue;
      }
      valid.push(file);
    }
    if (valid.length > 0) {
      setFiles((prev) => [...prev, ...valid]);
    }
  };

  const removeFile = (index: number): void => {
    setFiles((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    if (!user) return;
    if (files.length === 0) {
      setError("Please attach at least one claim document or damage photo.");
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      const result = await claimsService.analyzeClaim(files, formNotes, user);
      router.push(APP_ROUTES.CLAIM_DETAIL(result.sessionId));
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to submit claim for analysis.",
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-foreground">
          Submit New Claim
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Upload claim forms, repair invoices, or damage photographs to start
          automated LangGraph adjudication.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Claim Evidence & Notes</CardTitle>
          <CardDescription className="text-xs">
            Supported formats: PDF, PNG, JPG, WEBP (max 15 MB per file).
          </CardDescription>
        </CardHeader>

        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-5">
            <div
              role="button"
              tabIndex={0}
              onClick={() => fileInputRef.current?.click()}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                addFiles(e.dataTransfer.files);
              }}
              className="flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-border bg-muted/20 px-6 py-10 text-center transition-colors hover:border-primary/50 hover:bg-accent/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <UploadCloud
                className="mb-3 h-8 w-8 text-primary"
                aria-hidden="true"
              />
              <p className="text-sm font-medium text-foreground">
                Drop claim PDFs or damage photos here
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                or click to browse files from your device
              </p>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".pdf,.png,.jpg,.jpeg,.webp"
                className="hidden"
                onChange={(e) => addFiles(e.target.files)}
              />
            </div>

            {files.length > 0 && (
              <ul className="divide-y divide-border rounded-md border border-border">
                {files.map((file, idx) => (
                  <li
                    key={`${file.name}-${idx}`}
                    className="flex items-center justify-between px-3 py-2 text-xs"
                  >
                    <div className="flex items-center gap-2 truncate">
                      <FileUp
                        className="h-4 w-4 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <span className="truncate font-medium text-foreground">
                        {file.name}
                      </span>
                      <span className="font-mono text-[11px] text-muted-foreground">
                        ({(file.size / 1024).toFixed(1)} KB)
                      </span>
                    </div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={`Remove ${file.name}`}
                      onClick={() => removeFile(idx)}
                      className="h-7 w-7 text-muted-foreground hover:text-destructive"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  </li>
                ))}
              </ul>
            )}

            <div className="space-y-1.5">
              <Label htmlFor="form-notes">Incident Summary / Notes</Label>
              <Textarea
                id="form-notes"
                rows={4}
                value={formNotes}
                onChange={(e) => setFormNotes(e.target.value)}
                placeholder="Describe what happened, location, and any relevant police or repair reference numbers..."
              />
            </div>

            {error && (
              <div
                role="alert"
                className="rounded-md border border-destructive/30 bg-destructive/10 px-3 py-2 text-xs text-destructive"
              >
                {error}
              </div>
            )}

            <div className="flex justify-end">
              <Button type="submit" disabled={submitting} className="gap-2">
                <Send className="h-4 w-4" aria-hidden="true" />
                <span>
                  {submitting
                    ? "Running ClaimPilot Pipeline..."
                    : "Analyze & Submit Claim"}
                </span>
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}

