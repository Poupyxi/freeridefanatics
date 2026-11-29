import type { Metadata } from "next";
import ContactForm from "@/components/ContactForm";
import { CONTACT_EMAIL } from "@/lib/site";

export const metadata: Metadata = { title: "Contact", description: "Send a correction, a source or a partnership request to RidersFanatics.", alternates: { canonical: "/contact" } };

export default function ContactPage() {
  return (
    <div className="container" style={{ paddingBlock: 40 }}>
      <p className="eyebrow">Corrections · Sources · Partnerships</p>
      <h1 className="h1" style={{ margin: "8px 0 16px" }}>Contact RidersFanatics</h1>
      <p style={{ color: "var(--muted)", maxWidth: 560, marginBottom: 8 }}>Found an outdated result or a component we should recheck? Send the source and context that will help us verify it. English or French.</p>
      <p style={{ marginBottom: 32 }}>Prefer your email app? <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a></p>
      <ContactForm />
    </div>
  );
}
