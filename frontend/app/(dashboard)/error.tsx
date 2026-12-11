"use client";
import { ErrorState } from "@/components/ui/State";

export default function DashboardError({ reset }: { error: Error; reset: () => void }) {
  return <ErrorState title="This page couldn't load" onRetry={reset}>An unexpected error occurred. Your data is safe. Try again, and if it keeps happening, check that the API is running.</ErrorState>;
}
