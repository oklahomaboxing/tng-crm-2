import React, { useEffect, useState } from "react";
import "./PartnershipInterest.css";
import { SponsorTableIllustration } from "../components/tickets/SponsorIllustrations.jsx";
import PartnershipPhoto from "../components/tickets/PartnershipPhoto.jsx";
const API = (
  import.meta.env.VITE_API_URL ||
  "https://sea-lion-app-2-gxyfr.ondigitalocean.app"
).replace(/\/$/, "");
const money = (cents) =>
  (cents / 100).toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: cents % 100 ? 2 : 0,
    maximumFractionDigits: 2,
  });
export default function PartnershipInterest() {
  const eventId = window.location.pathname.match(
    /^\/events\/(\d+)\/partners\/?$/,
  )?.[1];
  const preview =
    new URLSearchParams(window.location.search).get("preview") === "1";
  const [data, setData] = useState(null),
    [error, setError] = useState(""),
    [kind, setKind] = useState("sponsor");
  const [tier, setTier] = useState("silver"),
    [busy, setBusy] = useState(false),
    [done, setDone] = useState(false);
  const [requestKey] = useState(() =>
    Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) =>
      byte.toString(16).padStart(2, "0"),
    ).join(""),
  );
  const [form, setForm] = useState({
    name: "",
    business_name: "",
    email: "",
    phone: "",
    details: "",
    consent: false,
    website_confirmation: "",
  });
  useEffect(() => {
    let alive = true;
    fetch(
      eventId
        ? `${API}/api/events/${eventId}/partners/${preview ? "draft" : "public"}`
        : `${API}/api/partnerships/public`,
      {
        cache: "no-store",
        ...(preview
          ? {
              headers: {
                Authorization: `Bearer ${localStorage.getItem("token") || ""}`,
              },
            }
          : {}),
      },
    )
      .then(async (r) => {
        const d = await r.json();
        if (!r.ok)
          throw Error(
            typeof d.detail === "string"
              ? d.detail
              : "This page is unavailable.",
          );
        if (alive) setData(d);
      })
      .catch((e) => {
        if (alive) setError(e.message);
      });
    return () => {
      alive = false;
    };
  }, [eventId, preview]);
  const field = (key, value) => setForm((f) => ({ ...f, [key]: value }));
  function choose(id) {
    setKind("sponsor");
    setTier(id);
    document
      .getElementById("partnership-form")
      ?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  async function submit(e) {
    e.preventDefault();
    if (busy || preview || done) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(
        eventId
          ? `${API}/api/events/${eventId}/partners/inquire`
          : `${API}/api/partnerships/inquire`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ...form,
            request_key: requestKey,
            campaign_version: data.version,
            kind,
            package_id: kind === "vendor" ? "vendor" : tier,
          }),
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw Error(
          typeof result.detail === "string"
            ? result.detail
            : "Please check your details and try again.",
        );
      setDone(true);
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
  const selected = data?.tiers.find((t) => t.id === tier);
  return (
    <main className="partnership-page">
      {preview && (
        <div className="partnership-draft">
          PRIVATE DRAFT · FOR OWNER REVIEW · NOT PUBLISHED · FORM SUBMISSION
          DISABLED
        </div>
      )}
      <nav className="partnership-nav">
        <a href="#top" aria-label="TNG Promotions">
          <img src="/tng-ticket-logo.jpg" alt="TNG Promotions" />
        </a>
        <span>FIGHT NIGHT. LOCAL BUSINESS. NEXT GENERATION.</span>
        <a href="#partnership-form">
          Let’s partner <span aria-hidden="true">→</span>
        </a>
      </nav>
      {error && (
        <div className="partnership-error" role="alert">
          {error}
        </div>
      )}
      {!data ? (
        <div className="partnership-loading" role="status">
          {error
            ? "Contact marketing@tngboxinggym.com for partnership inquiries."
            : "Loading partnership opportunities…"}
        </div>
      ) : (
        <>
          <section className="partnership-hero" id="top">
            <div>
              <p className="partnership-kicker">
                TNG PROMOTIONS / SPONSORS & VENDORS
              </p>
              <h1>{data.title}</h1>
              <p className="partnership-intro">{data.intro}</p>
              <div className="partnership-hero-actions">
                <a
                  className="partnership-button"
                  href="#packages"
                  onClick={() => setKind("sponsor")}
                >
                  Explore sponsorships →
                </a>
                <a href="#vendor" onClick={() => setKind("vendor")}>
                  Bring your business to fight night →
                </a>
              </div>
            </div>
            <aside className="partnership-event">
              <span className="partnership-event-label">
                YOUR NEXT CONNECTION
              </span>
              <PartnershipPhoto scene="boxing-fight" priority />
              <h2>{data.event_name}</h2>
              <p>{data.event_date || "Date to be confirmed"}</p>
              <p>{data.venue || "Venue to be confirmed"}</p>
              <span className="partnership-outline">
                SPONSOR A NIGHT. SUPPORT A JOURNEY.
              </span>
            </aside>
          </section>
          <section className="partnership-packages" id="packages">
            <header>
              <p className="partnership-kicker">01 / FIND YOUR CORNER</p>
              <h2>Four ways to show up.</h2>
              <p>
                Choose the level that fits your business. We’ll work through
                placement and details together.
              </p>
            </header>
            <div className="partnership-tier-grid">
              {data.tiers.map((item, index) => (
                <article
                  key={item.id}
                  className={`partnership-tier ${item.id === "gold" ? "partnership-tier-featured" : ""}`}
                >
                  <span className="partnership-tier-number">0{index + 1}</span>
                  <h3>{item.name}</h3>
                  <SponsorTableIllustration
                    seats={item.included_seats}
                    annual={item.billing_period === "annual"}
                    tone={item.id}
                  />
                  <p className="partnership-price">
                    {money(item.price_cents)}
                    <small>
                      {item.billing_period === "annual"
                        ? "per year · 12-month term"
                        : "per event"}
                    </small>
                  </p>
                  <ul>
                    {item.benefits.map((benefit) => (
                      <li key={benefit}>{benefit}</li>
                    ))}
                  </ul>
                  <button onClick={() => choose(item.id)}>
                    I’m interested <span aria-hidden="true">→</span>
                  </button>
                </article>
              ))}
            </div>
            <p className="partnership-caption">
              Branding placements are subject to venue approval and available
              inventory. Final deliverables are confirmed in writing before
              payment.
            </p>
          </section>
          <section
            className="partnership-benefit-gallery"
            aria-label="Sponsorship seating and branding illustrations"
          >
            <header>
              <p className="partnership-kicker">YOUR SPONSOR EXPERIENCE</p>
              <h2>A seat at the action. Your brand in the corner.</h2>
              <p>
                Bronze includes two seats. Silver includes four. Gold brings
                your team together at a table of eight. Platinum gives you a
                table of eight at each covered event.
              </p>
            </header>
            <div className="partnership-benefit-grid">
              <figure>
                <PartnershipPhoto scene="sponsor-table" />
                <figcaption>
                  <h3>A full table of eight</h3>
                  <p>
                    Gold: one selected event.
                    <br />
                    Platinum: each TNG Promotions fight event during the agreed
                    12-month term.
                  </p>
                </figcaption>
              </figure>
              <figure>
                <PartnershipPhoto scene="ring-corner" />
                <figcaption>
                  <h3>Corner-post branding</h3>
                  <p>
                    Included with Gold and Platinum, subject to available
                    placements and your final agreement.
                  </p>
                </figcaption>
              </figure>
            </div>
            <p className="partnership-caption">
              Photos are AI-generated illustrative concepts. Actual venues,
              table setups and event arrangements vary. Table location, artwork,
              covered events and the annual start date are confirmed in writing.
              Platinum covers a 12-month sponsorship term, not a monthly
              subscription.
            </p>
          </section>
          <section id="vendor" className="partnership-vendor">
            <div>
              <p className="partnership-kicker">02 / MEET YOUR NEXT CUSTOMER</p>
              <h2>
                Your business.
                <br />
                Our fight-night floor.
              </h2>
              <p>
                Showcase your products, meet local boxing fans, and be part of
                the event.
              </p>
              <PartnershipPhoto scene="vendor-market" />
              <p className="partnership-vendor-details">
                {data.vendor_details}
              </p>
            </div>
            <aside>
              <span>VENDOR BOOTH</span>
              <p className="partnership-vendor-price">
                {money(data.vendor_price_cents)}
              </p>
              <p>per event · subject to approval</p>
              <a
                className="partnership-button"
                href="#partnership-form"
                onClick={() => setKind("vendor")}
              >
                Ask about a booth →
              </a>
              <small>
                Tell us what you sell and what you need. We’ll confirm fit and
                availability before invoicing.
              </small>
            </aside>
          </section>
          {data.previous_partners.length > 0 && (
            <section className="partnership-history">
              <p className="partnership-kicker">
                03 / OUR SPONSORSHIP COMMUNITY
              </p>
              <h2>Businesses that have backed fight night.</h2>
              <p>
                Selected sponsor relationships recorded for previous TNG events.
              </p>
              <div>
                {data.previous_partners.map((partner) => (
                  <article key={partner.prospect_id}>
                    <h3>{partner.business_name}</h3>
                    <p>{partner.event_name}</p>
                    <small>{partner.event_date}</small>
                  </article>
                ))}
              </div>
            </section>
          )}
          <section className="partnership-contact" id="partnership-form">
            <div>
              <p className="partnership-kicker">
                LET’S BUILD THE NEXT FIGHT NIGHT
              </p>
              <h2>Start the conversation.</h2>
              <p>
                Tell us about your business. The TNG team will follow up to
                discuss the right fit.
              </p>
              <p>
                No payment is collected here.
                <br />
                No account needed.
              </p>
              <a href="mailto:marketing@tngboxinggym.com">
                marketing@tngboxinggym.com
              </a>
            </div>
            <div className="partnership-form-card">
              {done ? (
                <div role="status" className="partnership-thanks">
                  <span aria-hidden="true">✓</span>
                  <h3>You’re on our radar.</h3>
                  <p>
                    We received your{" "}
                    {kind === "vendor" ? "vendor" : "sponsorship"} inquiry. TNG
                    will follow up using the contact details you provided.
                  </p>
                  <p>
                    This inquiry does not reserve a booth or sponsorship
                    placement.
                  </p>
                </div>
              ) : (
                <>
                  <div className="partnership-tabs" aria-label="Inquiry type">
                    {["sponsor", "vendor"].map((value) => (
                      <button
                        type="button"
                        key={value}
                        aria-pressed={kind === value}
                        onClick={() => setKind(value)}
                      >
                        {value === "sponsor"
                          ? "Become a sponsor"
                          : "Become a vendor"}
                      </button>
                    ))}
                  </div>
                  <form onSubmit={submit}>
                    <fieldset disabled={busy}>
                      <label>
                        {kind === "sponsor"
                          ? "Sponsorship level"
                          : "Vendor booth"}
                        {kind === "sponsor" ? (
                          <select
                            value={tier}
                            onChange={(e) => setTier(e.target.value)}
                          >
                            {data.tiers.map((t) => (
                              <option key={t.id} value={t.id}>
                                {t.name} — {money(t.price_cents)}
                                {t.billing_period === "annual"
                                  ? " / year"
                                  : " / event"}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <strong>
                            {money(data.vendor_price_cents)} per event
                          </strong>
                        )}
                      </label>
                      <div className="partnership-fields">
                        <label>
                          Your name
                          <input
                            required
                            autoComplete="name"
                            minLength={2}
                            maxLength={160}
                            value={form.name}
                            onChange={(e) => field("name", e.target.value)}
                          />
                        </label>
                        <label>
                          Business / organization
                          <input
                            required
                            autoComplete="organization"
                            minLength={2}
                            maxLength={200}
                            value={form.business_name}
                            onChange={(e) =>
                              field("business_name", e.target.value)
                            }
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
                          <span>
                            Phone <small>optional</small>
                          </span>
                          <input
                            type="tel"
                            autoComplete="tel"
                            maxLength={40}
                            value={form.phone}
                            onChange={(e) => field("phone", e.target.value)}
                          />
                        </label>
                      </div>
                      <label>
                        {kind === "vendor"
                          ? "What do you sell? Any setup or power needs?"
                          : "Tell us about your business and goals"}
                        <textarea
                          rows={4}
                          maxLength={2000}
                          value={form.details}
                          onChange={(e) => field("details", e.target.value)}
                        />
                      </label>
                      <div className="partnership-trap" aria-hidden="true">
                        <label>
                          Leave empty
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
                      <label className="partnership-consent">
                        <input
                          type="checkbox"
                          required
                          checked={form.consent}
                          onChange={(e) => field("consent", e.target.checked)}
                        />
                        <span>
                          I agree to be contacted by TNG about this inquiry.
                          This does not subscribe me to marketing messages.
                        </span>
                      </label>
                      <button
                        className="partnership-button"
                        type="submit"
                        disabled={busy || preview}
                      >
                        {preview
                          ? "Draft preview — not accepting inquiries"
                          : busy
                            ? "Sending your inquiry…"
                            : `Send ${kind === "vendor" ? "vendor" : selected?.name || "sponsorship"} inquiry →`}
                      </button>
                      <p className="partnership-form-note">
                        Your contact details are used to respond to this inquiry
                        and coordinate event partnerships.
                      </p>
                    </fieldset>
                  </form>
                </>
              )}
            </div>
          </section>
          <div className="partnership-terms">{data.terms}</div>
        </>
      )}
      <footer className="partnership-footer">
        <strong>TNG PROMOTIONS</strong>
        <span>THE NEXT GENERATION · EARNED NOT GIVEN</span>
        <a href="mailto:marketing@tngboxinggym.com">Contact the team →</a>
      </footer>
    </main>
  );
}
