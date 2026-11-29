import Link from "next/link";
import SiteChrome from "@/components/SiteChrome";

export const metadata = { title: "Page not found", robots: { index: false, follow: false } };

export default function NotFound() {
  return (
    <SiteChrome>
    <div className="container" style={{ paddingBlock: 96 }}>
      <p className="eyebrow">404</p>
      <h1 className="h1" style={{ margin: "8px 0 16px" }}>Off the trail</h1>
      <p style={{ color: "var(--muted)", marginBottom: 24 }}>This page does not exist or has moved.</p>
      <Link href="/" className="btn btn-solid">Back home</Link>
    </div>
    </SiteChrome>
  );
}
