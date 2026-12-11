import type { ReactNode } from "react";
import Button from "@/components/ui/Button";

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-line/70 ${className}`} aria-hidden="true" />;
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card text-center" role="status">
      <h3 className="text-base font-bold">{title}</h3>
      {children && <p className="mx-auto mt-2 max-w-md text-sm text-mute">{children}</p>}
    </div>
  );
}

export function ErrorState({ title = "Something went wrong", children, onRetry }: { title?: string; children?: ReactNode; onRetry?: () => void }) {
  return (
    <div className="card border-down/40 text-center" role="alert">
      <h3 className="text-base font-bold text-down">{title}</h3>
      {children && <p className="mx-auto mt-2 max-w-md text-sm text-fg2">{children}</p>}
      {onRetry && <Button variant="secondary" size="sm" onClick={onRetry} className="mt-4">Try again</Button>}
    </div>
  );
}
