import Link from "next/link";
import Logo from "@/components/Logo";
import Button from "@/components/ui/Button";

export default function NotFound() {
  return (
    <main id="main" className="grid min-h-screen place-items-center px-5 text-center">
      <div>
        <Link href="/" aria-label="QUANTORA home" className="mb-10 inline-block"><Logo /></Link>
        <p className="fig text-sm text-mute">404</p>
        <h1 className="mt-2 text-3xl font-extrabold">That page doesn&apos;t exist</h1>
        <p className="mt-3 text-sm text-fg2">The link may be old or mistyped.</p>
        <div className="mt-8 flex justify-center gap-3"><Button href="/">Go home</Button><Button href="/dashboard" variant="secondary">Open dashboard</Button></div>
      </div>
    </main>
  );
}
