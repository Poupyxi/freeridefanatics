"use client";
import Link from "next/link";
import { useState } from "react";
import { IS_PREPROD_CLIENT, NEWSLETTER_FORM_URL } from "@/lib/site-public";

/** Formulaire Brevo (balisage d'origine .cta-form) ; désactivé en préproduction. */
export default function Newsletter() {
  const [status, setStatus] = useState<"idle" | "sent" | "error">("idle");
  if (IS_PREPROD_CLIENT) {
    return (
      <>
        <form className="cta-form is-preview" aria-label="Newsletter preview">
          <label className="cta-field-label" htmlFor="newsletter-email-preview">Email address</label>
          <div className="cta-field-row"><input id="newsletter-email-preview" type="email" placeholder="you@example.com" disabled /><button type="button" disabled>Subscribe <span aria-hidden="true">→</span></button></div>
        </form>
        <div className="fineprint"><strong>Preview only.</strong> Signup is disabled in preproduction. · <Link href="/privacy">Privacy</Link></div>
      </>
    );
  }
  return (
    <>
      <form
        className="cta-form" action={NEWSLETTER_FORM_URL} method="post" target="brevo-newsletter-response" acceptCharset="UTF-8"
        onSubmit={(e) => {
          const f = e.currentTarget;
          if ((f.elements.namedItem("email_address_check") as HTMLInputElement)?.value) { e.preventDefault(); return; }
          if (!f.checkValidity()) { e.preventDefault(); setStatus("error"); return; }
          setStatus("sent");
        }}
      >
        <label className="cta-field-label" htmlFor="newsletter-email">Email address</label>
        <div className="cta-field-row">
          <input id="newsletter-email" name="EMAIL" type="email" autoComplete="email" inputMode="email" placeholder="you@example.com" required />
          <button type="submit">Subscribe <span aria-hidden="true">→</span></button>
        </div>
        <span className="nl-trap" aria-hidden="true"><label>Leave this empty<input name="email_address_check" type="text" tabIndex={-1} autoComplete="off" /></label></span>
        <input name="locale" type="hidden" value="fr" />
      </form>
      <p className="cta-status" aria-live="polite">{status === "sent" ? "Thanks! Check your inbox to confirm your subscription." : status === "error" ? "Please enter a valid email address." : ""}</p>
      <iframe className="newsletter-response" name="brevo-newsletter-response" title="Newsletter subscription response" tabIndex={-1} aria-hidden="true" />
      <div className="fineprint">Free · No spam · Unsubscribe anytime · <Link href="/privacy">Privacy</Link></div>
    </>
  );
}
