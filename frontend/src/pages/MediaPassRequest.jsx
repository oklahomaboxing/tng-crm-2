import React, { useEffect, useState } from "react";
import "./MediaPassRequest.css";
const API = (
  import.meta.env.VITE_API_URL ||
  "https://sea-lion-app-2-gxyfr.ondigitalocean.app"
).replace(/\/$/, "");
const keyFor = (id) => `tng-media-checkout-${id}`;
function sessionKey(id) {
  let key = sessionStorage.getItem(keyFor(id));
  if (!key) {
    key = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
      byte.toString(16).padStart(2, "0"),
    ).join("");
    sessionStorage.setItem(keyFor(id), key);
  }
  return key;
}
const roles = [
  ["photographer", "Photographer"],
  ["videographer", "Videographer"],
  ["journalist", "Journalist / writer"],
  ["broadcaster", "Broadcaster"],
  ["content_creator", "Content creator"],
  ["other", "Other media"],
];
export default function MediaPassRequest() {
  const eventId = window.location.pathname.match(
    /^\/events\/(\d+)\/media\/?$/,
  )?.[1];
  const [event, setEvent] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [done, setDone] = useState(false),
    [payment, setPayment] = useState(null);
  const [form, setForm] = useState({
    name: "",
    email: "",
    phone: "",
    outlet: "",
    role: "photographer",
    website: "",
    team_size: 1,
    coverage: "",
    referred_by:
      new URLSearchParams(window.location.search).get("ref")?.slice(0, 160) ||
      "",
    acknowledge: false,
    website_confirmation: "",
  });
  useEffect(() => {
    let alive = true;
    fetch(`${API}/api/events/${eventId}/media/public`, { cache: "no-store" })
      .then(async (r) => {
        const d = await r.json();
        if (!r.ok) throw Error("This media request page is unavailable.");
        if (alive) setEvent(d);
      })
      .catch((e) => {
        if (alive) setError(e.message);
      });
    return () => {
      alive = false;
    };
  }, [eventId]);
  useEffect(() => {
    if (!new URLSearchParams(window.location.search).has("media_payment"))
      return;
    let alive = true;
    let timer;
    let attempts = 0;
    async function check() {
      try {
        const r = await fetch(
          `${API}/api/events/${eventId}/media/payment-status`,
          {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ checkout_key: sessionKey(eventId) }),
            cache: "no-store",
          },
        );
        const d = await r.json();
        if (!r.ok)
          throw Error(
            typeof d.detail === "string"
              ? d.detail
              : "Could not check payment.",
          );
        if (!alive) return;
        setPayment(d);
        setDone(true);
        if (d.payment_status !== "paid" && ++attempts < 20)
          timer = setTimeout(check, 3000);
      } catch (e) {
        if (alive) setError(e.message);
      }
    }
    check();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [eventId]);
  const field = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  async function submit(e) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const r = await fetch(`${API}/api/events/${eventId}/media/apply`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, checkout_key: sessionKey(eventId) }),
      });
      const d = await r.json();
      if (!r.ok)
        throw Error(
          typeof d.detail === "string"
            ? d.detail
            : "Please check the form fields and try again.",
        );
      if (d.checkout_url) {
        window.location.assign(d.checkout_url);
        return;
      }
      if (d.payment_status === "paid") {
        window.location.assign(
          window.location.pathname + "?media_payment=return",
        );
        return;
      }
      setDone(true);
      setForm((f) => ({ ...f, name: "", email: "", phone: "", coverage: "" }));
    } catch (e) {
      setError(
        e.message === "Failed to fetch"
          ? "Could not connect. Your form is still here; please try again."
          : e.message,
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="media-request">
      <div className="media-request-card">
        <header>
          <img src="/tng-ticket-logo.jpg" alt="TNG — The Next Generation" />
          <p className="media-eyebrow">TNG PROMOTIONS // PRESS & MEDIA</p>
          <h1>Request a Media Pass</h1>
          {event?.open && (
            <>
              <h2>{event.event_name}</h2>
              <p className="media-event-details">
                {event.event_date}
                {event.venue ? " · " + event.venue : ""}
              </p>
            </>
          )}
        </header>
        {error && (
          <div className="media-request-error" role="alert">
            {error}
          </div>
        )}
        {done ? (
          <section className="media-confirmation" role="status">
            <h2>
              {payment?.payment_status === "paid" &&
              payment?.application_status === "approved"
                ? "Media Pass Approved"
                : "Application saved"}
            </h2>
            {payment?.ticket_url ? (
              <>
                <p>
                  Your payment is verified. Your QR media pass is being emailed
                  to you. Present it at fight check-in.
                </p>
                <a className="media-submit" href={payment.ticket_url}>
                  View QR Media Pass
                </a>
              </>
            ) : (
              <>
                <p>
                  {payment
                    ? payment.payment_status === "paid"
                      ? "Payment is recorded, but your application needs staff review before a pass can be issued. Contact TNG; do not pay again."
                      : "Payment has not yet been verified. A checkout return does not confirm payment. Approval and QR delivery follow verified payment."
                    : "If this email already has an application, your original request is retained. Use your original payment session or contact TNG for assistance."}
                </p>
                {payment?.checkout_url && (
                  <a className="media-submit" href={payment.checkout_url}>
                    Return to secure payment
                  </a>
                )}
                <p>
                  Contact marketing@tngboxinggym.com if payment was taken but
                  your pass is not available. Do not pay twice.
                </p>
              </>
            )}
          </section>
        ) : !event ? (
          <p role="status">
            {error
              ? "Contact marketing@tngboxinggym.com for assistance."
              : "Loading event…"}
          </p>
        ) : !event.open ? (
          <section>
            <h2>Applications are currently closed</h2>
            <p>
              Contact{" "}
              <a href="mailto:marketing@tngboxinggym.com">
                marketing@tngboxinggym.com
              </a>{" "}
              for media inquiries.
            </p>
          </section>
        ) : (
          <>
            <p className="media-intro">
              Photographers, videographers, journalists and creators: complete
              this form, then pay securely for event coverage access. Media
              passes are $60 per person; approval and a QR pass follow verified
              payment. Share this page with your outlet or media team.
            </p>
            <form onSubmit={submit}>
              <fieldset disabled={busy}>
                <div className="media-grid">
                  <label>
                    Full name
                    <input
                      required
                      autoComplete="name"
                      maxLength={160}
                      value={form.name}
                      onChange={(e) => field("name", e.target.value)}
                    />
                  </label>
                  <label>
                    Email
                    <input
                      required
                      type="email"
                      autoComplete="email"
                      maxLength={255}
                      value={form.email}
                      onChange={(e) => field("email", e.target.value)}
                    />
                  </label>
                  <label>
                    Mobile number <small>optional</small>
                    <input
                      type="tel"
                      autoComplete="tel"
                      placeholder="+1 (405) 555-0123"
                      maxLength={40}
                      value={form.phone}
                      onChange={(e) => field("phone", e.target.value)}
                    />
                  </label>
                  <label>
                    Outlet / company
                    <input
                      required
                      placeholder="Independent creators welcome"
                      maxLength={200}
                      value={form.outlet}
                      onChange={(e) => field("outlet", e.target.value)}
                    />
                  </label>
                  <label>
                    Media role
                    <select
                      value={form.role}
                      onChange={(e) => field("role", e.target.value)}
                    >
                      {roles.map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Number of passes ($60 each)
                    <input
                      required
                      type="number"
                      min={1}
                      max={10}
                      value={form.team_size}
                      onChange={(e) =>
                        field("team_size", Number(e.target.value))
                      }
                    />
                  </label>
                </div>
                <label>
                  Website or social profile <small>optional</small>
                  <input
                    type="url"
                    placeholder="https://instagram.com/youroutlet"
                    maxLength={500}
                    value={form.website}
                    onChange={(e) => field("website", e.target.value)}
                  />
                </label>
                <label>
                  Referred by a fighter? <small>optional</small>
                  <input
                    maxLength={160}
                    value={form.referred_by}
                    onChange={(e) => field("referred_by", e.target.value)}
                  />
                </label>
                <label>
                  Coverage plans or questions <small>optional</small>
                  <textarea
                    rows={3}
                    maxLength={2000}
                    value={form.coverage}
                    onChange={(e) => field("coverage", e.target.value)}
                  />
                </label>
                <div className="media-honeypot" aria-hidden="true">
                  <label>
                    Leave this field empty
                    <input
                      tabIndex={-1}
                      autoComplete="off"
                      value={form.website_confirmation}
                      onChange={(e) =>
                        field("website_confirmation", e.target.value)
                      }
                    />
                  </label>
                </div>
                <label className="media-ack">
                  <input
                    required
                    type="checkbox"
                    checked={form.acknowledge}
                    onChange={(e) => field("acknowledge", e.target.checked)}
                  />
                  <span>
                    I agree to pay $60 per person. My media pass is approved and
                    emailed as a QR code after payment is verified. Venue and
                    commission rules still apply.
                  </span>
                </label>
                <button className="media-submit" type="submit" disabled={busy}>
                  {busy
                    ? "Opening secure payment…"
                    : `Continue to Payment — $${60 * form.team_size}`}
                </button>
              </fieldset>
            </form>
            <p className="media-privacy">
              Your details are used to issue your media pass, deliver your QR
              code by email and coordinate event coverage. This form does not
              sign you up for marketing texts or gym membership.
            </p>
          </>
        )}
        <footer>
          <a href="mailto:marketing@tngboxinggym.com">
            marketing@tngboxinggym.com
          </a>
          <span>THE NEXT GENERATION · EARNED NOT GIVEN</span>
        </footer>
      </div>
    </main>
  );
}
