"use client";
import { useRef, useState } from "react";
import styles from "./ContactForm.module.css";

const REASONS = ["Data correction", "New source or equipment update", "Partnership or media", "Website issue", "Other"];

export default function ContactForm() {
  const started = useRef(0);
  const [state, setState] = useState<"idle" | "sending" | "sent" | "error">("idle");
  return (
    <form
      className={styles.form}
      method="POST"
      action="/contact-submit.php"
      onFocus={() => { started.current ||= Date.now(); }}
      onSubmit={async (e) => {
        e.preventDefault();
        setState("sending");
        const fd = new FormData(e.currentTarget);
        fd.set("form_started", String(Math.floor((started.current || Date.now()) / 1000)));
        try {
          const res = await fetch("/contact-submit.php", { method: "POST", body: fd, headers: { Accept: "application/json" } });
          setState(res.ok ? "sent" : "error");
        } catch { setState("error"); }
      }}
    >
      <label>Name *<input name="name" required maxLength={120} autoComplete="name" /></label>
      <label>Email *<input name="email" type="email" required autoComplete="email" /></label>
      <label>Reason *
        <select name="reason" required defaultValue="">
          <option value="" disabled>Choose one</option>
          {REASONS.map((r) => <option key={r}>{r}</option>)}
        </select>
      </label>
      <label>Relevant page<input name="page" type="url" placeholder="https://" /></label>
      <label>Message *<textarea name="message" required minLength={10} maxLength={5000} rows={6} /></label>
      <label className="sr-only" aria-hidden="true">Company<input name="company" tabIndex={-1} autoComplete="off" /></label>
      <label className={styles.check}><input type="checkbox" name="consent" value="yes" required /> I agree that RidersFanatics uses these details to answer my request. See the <a href="/privacy">privacy policy</a>. *</label>
      <button className="btn btn-solid" disabled={state === "sending"}>{state === "sending" ? "Sending…" : "Send message"}</button>
      <p role="status">{state === "sent" && "Thank you — your message has been sent."}{state === "error" && "Something went wrong. Please email us directly."}</p>
    </form>
  );
}
