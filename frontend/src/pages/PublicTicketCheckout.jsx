import {publicTicketUrl} from '../services/ticketLinks';
import {purchaseAttempt,clearPurchaseAttempt} from '../services/ticketPurchaseAttempt';
import React, { useEffect, useMemo, useState, useRef } from "react";

const API =
  import.meta.env.VITE_API_URL ||
  "http://127.0.0.1:8000";

function money(cents) {
  return `$${((Number(cents) || 0) / 100).toFixed(2)}`;
}

export default function PublicTicketCheckout({eventId: portalEventId,sellerCode: portalSellerCode} = {}) {
  const match =
    window.location.pathname.match(
      /^\/events\/(\d+)\/tickets\/?$/
    );

  const eventId = String(portalEventId || match?.[1] || '');

  const params = new URLSearchParams(
    window.location.search
  );

  const sellerCode =
    portalSellerCode || params.get("seller") || "";

  const paymentStatus =
    params.get("ticket_payment");

  const returnedOrderId =
    params.get("order");
  const accessToken = params.get("access_token") || "";
  const attemptRef = useRef(null);
  const purchaseBusy = useRef(false);
  const [savedOrderId,setSavedOrderId]=useState(null);
  const [confirmedPaymentState, setConfirmedPaymentState] = useState(null);
  const [lookupEmail, setLookupEmail] = useState("");
  useEffect(()=>{
    function restored(e){if(e.persisted){purchaseBusy.current=false;setSubmitting(false);setMessage('You returned from Clover. Check your saved order status before paying again. A pending bank charge is not a confirmed ticket purchase.')}}
    window.addEventListener('pageshow',restored);return()=>window.removeEventListener('pageshow',restored);
  },[]);

  const [lookupAttempt, setLookupAttempt] = useState(0);

  const [data, setData] = useState(null);

  const [quantities, setQuantities] =
    useState({});

  const [buyerName, setBuyerName] =
    useState("");

  const [buyerEmail, setBuyerEmail] =
    useState("");

  const [ticketSmsConsent, setTicketSmsConsent] = useState(false);

  const [buyerPhone, setBuyerPhone] =
    useState("");

  const [loading, setLoading] =
    useState(true);

  const [submitting, setSubmitting] =
    useState(false);

  const [message, setMessage] =
    useState("");

  const [tickets, setTickets] =
    useState([]);

  const [receipt, setReceipt] =
    useState("");

  useEffect(() => {
    if (!eventId) return;
    // Paid-order retrieval remains available after seller sales close.
    if (["success", "failure"].includes(paymentStatus) && returnedOrderId) {
      setData({ ticket_types: [] });
      setLoading(false);
      return;
    }

    async function load() {
      try {
        setLoading(true);

        let url =
          `${API}/api/ticketing/public/events/` +
          `${eventId}/tickets`;

        if (sellerCode) {
          url +=
            `?seller=${encodeURIComponent(
              sellerCode
            )}`;
        }

        const response =
          await fetch(url);

        const body =
          await response.json();

        if (!response.ok) {
          throw new Error(
            body.detail ||
            "Could not load event tickets"
          );
        }

        if (body.sales_closed && body.redirect_seller_code) {
          const next = new URL(publicTicketUrl(eventId,body.redirect_seller_code,window.location.origin));
          next.searchParams.set('sales_notice', 'cutoff');
          window.location.replace(next.toString());
          return;
        }
        setData(body);

        const initial = {};

        (body.ticket_types || []).forEach(
          (ticket) => {
            initial[ticket.id] = 0;
          }
        );

        setQuantities(initial);
      } catch (error) {
        setMessage(error.message);
      } finally {
        setLoading(false);
      }
    }

    load();
  }, [eventId, sellerCode, paymentStatus, returnedOrderId]);

  async function rerouteClosedSales(status) {
    if (status !== 403) return false;
    try {
      const response = await fetch(`${API}/api/ticketing/public/events/${eventId}/tickets?seller=${encodeURIComponent(sellerCode)}`);
      const body = await response.json();
      if (response.ok && body.sales_closed && body.redirect_seller_code) {
        const next = new URL(publicTicketUrl(eventId,body.redirect_seller_code,window.location.origin));
        next.searchParams.set('sales_notice', 'cutoff');
        window.location.replace(next.toString());
        return true;
      }
    } catch { /* Keep the original sales error if the availability refresh fails. */ }
    return false;
  }

  const total = useMemo(() => {
    if (!data) return 0;

    return (
      data.ticket_types || []
    ).reduce(
      (sum, ticket) =>
        sum +
        (Number(
          quantities[ticket.id]
        ) || 0) *
          Number(ticket.price_cents || 0),
      0
    );
  }, [data, quantities]);

  useEffect(() => {
    if (
      !["success", "failure"].includes(paymentStatus) ||
      !returnedOrderId
    ) {
      return;
    }

    let cancelled = false;

    async function retrieveTickets() {
      let saved;

      try {
        saved = JSON.parse(
          localStorage.getItem(
            "tngPendingTicketOrder"
          ) || "{}"
        );
      } catch {
        saved = {};
      }

      const email = lookupEmail.trim() || (String(saved.orderId) === returnedOrderId ? saved.email : "");

      if (!email && !accessToken) {
        setMessage(
          "Enter the email used for this order to retrieve your tickets."
        );
        return;
      }

      let attempt = 0;
      while (!cancelled) {
        attempt += 1;
        if (cancelled) return;

        try {
          const response = await fetch(
            `${API}/api/ticketing/public/orders/` +
              `${returnedOrderId}/tickets` +
              (accessToken ? `?access_token=${encodeURIComponent(accessToken)}` : `?email=${encodeURIComponent(email)}`)
          );

          const body =
            await response.json();
          if (!response.ok) {
            if (!cancelled) setMessage(body.detail || "Could not retrieve tickets. Please retry.");
            return;
          }
          if (cancelled) return;
          setConfirmedPaymentState(body.payment_status);
          if (body.payment_status === 'failed') {
            setMessage(body.payment_failure === 'declined' ? 'Payment declined. Your tickets were not issued. Try another payment method or contact TNG.' : 'Payment failed. Your tickets were not issued. Contact TNG or return to ticket selection.');
            return;
          }
          if (['refunded','partial_refund'].includes(body.payment_status)) {
            setMessage('This order has a refund recorded. Contact TNG before making another payment.');return;
          }
          if (body.payment_status === 'paid') setMessage('Payment confirmed. Preparing your tickets—do not pay again.');
          else if (attempt >= 8) setMessage('Payment not confirmed yet. Keep this screen open; we will keep checking. Do not pay again. Contact TNG with your order number if you need help.');

          if (
            response.ok &&
            body.payment_status === "paid" &&
            body.tickets?.length
          ) {
            setTickets(body.tickets);
            clearPurchaseAttempt();
            setReceipt(
              body.receipt_number || ""
            );

            setMessage(
              "Payment successful. Your tickets are ready."
            );

            return;
          }
        } catch {
          if (!cancelled) setMessage('Unable to check payment right now. Your order stays open and automatic checking continues. Do not pay again.');
        }

        await new Promise((resolve) =>
          setTimeout(resolve, attempt < 8 ? 2000 : 10000)
        );
      }

      if (!cancelled) setMessage(
        "Payment confirmation is still pending. Do not pay again. Retry ticket lookup or contact TNG with your order number."
      );
    }

    retrieveTickets();

    return () => {
      cancelled = true;
    };
  }, [
    paymentStatus,
    returnedOrderId, accessToken, lookupEmail, lookupAttempt,
  ]);

  async function purchaseTickets(event) {
    event.preventDefault();
    if (purchaseBusy.current) return;

    setMessage("");

    const items = (
      data?.ticket_types || []
    )
      .map((ticket) => ({
        ticket_type_id: ticket.id,
        quantity:
          Number(
            quantities[ticket.id]
          ) || 0,
      }))
      .filter(
        (item) =>
          item.quantity > 0
      );

    if (!items.length) {
      setMessage(
        "Select at least one ticket."
      );
      return;
    }

    if (total <= 0) {
      setMessage(
        "Select at least one paid ticket."
      );
      return;
    }

    if (
      !buyerName.trim() ||
      !buyerEmail.trim() || (ticketSmsConsent && !buyerPhone.trim())
    ) {
      setMessage(
        "Name and email are required. Enter a mobile number if you choose ticket texts."
      );
      return;
    }

    try {
      purchaseBusy.current = true;
      setSubmitting(true);
      const details = {buyer_name: buyerName.trim(), buyer_email: buyerEmail.trim().toLowerCase(),
        buyer_phone: ticketSmsConsent ? buyerPhone.trim() : null, ticket_sms_consent: ticketSmsConsent,
        seller_code: sellerCode || null, items};
      const attempt = purchaseAttempt({eventId, details, quotedTotalCents:total}, attemptRef.current);
      attemptRef.current = attempt;


      const orderResponse =
        await fetch(
          `${API}/api/ticketing/public/events/` +
            `${eventId}/orders`,
          {
            method: "POST",
            headers: {
              "Content-Type":
                "application/json",
            },
            body: JSON.stringify({...details, request_key: attempt.key}),
          }
        );

      const order =
        await orderResponse.json();

      if (!orderResponse.ok) {
        if (await rerouteClosedSales(orderResponse.status)) return;
        throw new Error(
          order.detail ||
          "Could not create ticket order"
        );
      }

      setSavedOrderId(order.order_id);
      try { localStorage.setItem(
        "tngPendingTicketOrder",
        JSON.stringify({
          orderId: order.order_id,
          email: buyerEmail
            .trim()
            .toLowerCase(),
          eventId,
        })
      );

      } catch { /* Restricted storage must not stop Clover checkout. */ }

      const checkoutResponse =
        await fetch(
          `${API}/api/ticketing/public/orders/` +
            `${order.order_id}/checkout`,
          {
            method: "POST",
          }
        );

      const checkout =
        await checkoutResponse.json();

      if (!checkoutResponse.ok) {
        if (await rerouteClosedSales(checkoutResponse.status)) return;
        throw new Error(
          checkout.detail ||
          "Could not start Clover checkout"
        );
      }

      if (checkout.status === "paid") {
        window.location.href =
          checkout.ticket_url || `/events/${eventId}/tickets?ticket_payment=success&order=${order.order_id}`;
        return;
      }

      if (!checkout.checkout_url) {
        throw new Error(
          "Clover did not return a payment link"
        );
      }

      window.location.href =
        checkout.checkout_url;
    } catch (error) {
      setMessage(error.message);
      setSubmitting(false);
      purchaseBusy.current = false;
    }
  }

  if (loading) {
    return (
      <div style={styles.center}>
        Loading tickets...
      </div>
    );
  }

  if (!data) {
    return (
      <div style={styles.center}>
        {message ||
          "Event tickets unavailable."}
      </div>
    );
  }

  if (tickets.length) {
    return (
      <main style={styles.page}>
        <section style={styles.container}>
          <div style={styles.logo}>
            TNG PROMOTIONS
          </div>

          <h1 style={styles.title}>
            Your Tickets
          </h1>

          <div style={styles.success}>
            Payment Successful
          </div>

          {receipt && (
            <div style={styles.receipt}>
              Receipt: {receipt}
            </div>
          )}

          <button type="button" onClick={() => window.print()}>Print / Save Tickets</button>
          <div style={styles.ticketGrid}>
            {tickets.map(
              (ticket) => (
                <article
                  key={ticket.id}
                  style={styles.ticket}
                >
                  <h2>
                    {
                      [ticket.ticket_type_name, ticket.ticket_number].filter(Boolean).join(' · ')
                    }
                  </h2>

                  <div>
                    {money(
                      ticket.price_cents
                    )}
                  </div>

                  <div
                    style={{
                      margin:
                        "14px 0",
                    }}
                  >
                    {ticket.qr_png_base64 ? (
                      <img
                        src={
                          "data:image/png;base64," +
                          ticket.qr_png_base64
                        }
                        width="240"
                        height="240"
                        alt="Ticket QR"
                      />
                    ) : (
                      <div>
                        QR unavailable. Contact TNG for help.
                      </div>
                    )}
                  </div>

                  <strong>
                    {
                      ticket.status
                    }
                  </strong>

                  <p>
                    Show this QR code
                    at the door.
                  </p>
                </article>
              )
            )}
          </div>
        </section>
      </main>
    );
  }

  if (["success", "failure"].includes(paymentStatus) && returnedOrderId) {
    return <main style={styles.page}><section style={styles.container}>
      <h1>Your Ticket Order #{returnedOrderId}</h1>
      <p role="status">{message || "Waiting for payment confirmation…"}</p>
      {!accessToken && <label>Email used for this order
        <input type="email" value={lookupEmail} onChange={(e) => setLookupEmail(e.target.value)} />
      </label>}
      <button type="button" onClick={() => setLookupAttempt((n) => n + 1)}>Retry Ticket Lookup</button>
      {confirmedPaymentState==='failed' ? <button type="button" onClick={()=>{clearPurchaseAttempt();window.location.href=`/events/${eventId}/tickets${sellerCode?'?seller='+encodeURIComponent(sellerCode):''}`}}>Return to ticket selection</button> : <p>Please do not purchase again while we confirm this payment. This screen keeps checking automatically.</p>}
      <p><a href="mailto:marketing@tngboxinggym.com">Contact TNG for help</a></p>
    </section></main>;
  }

  return (
    <main style={styles.page}>
      <section style={styles.container}>
        <div style={styles.logo}>
          TNG PROMOTIONS
        </div>

        <h1 style={styles.title}>
          {data.seller ? `${data.seller.display_name || data.seller.name} · Ticket Sales` : data.event?.name}
        </h1>
        {data.seller && <h2 style={{fontSize:22,textAlign:'center'}}>{data.event?.name}</h2>}

        <div style={styles.eventInfo}>
          {data.event?.event_date}
          {data.event?.venue
            ? ` · ${data.event.venue}`
            : ""}
        </div>

        {params.get('sales_notice') === 'cutoff' && <div role="status" style={{ padding: 16, marginBottom: 16, border: '1px solid #d71920', borderRadius: 8 }}>Fighter ticket sales have closed. You can still buy tickets directly from TNG Promotions. This purchase will be credited to TNG Promotions.</div>}
        {data.seller && (
          <div style={styles.seller}>
            Supporting{" "}
            <strong>
              {data.seller.display_name ||
                data.seller.name}
            </strong>
          </div>
        )}

        {paymentStatus ===
          "failure" && (
          <div style={styles.error}>
            Payment has not been confirmed on this page. If you already submitted a payment, contact TNG before trying again.
          </div>
        )}

        {message && (
          <div style={styles.message}>
            {message}
          </div>
        )}

        {savedOrderId&&!submitting&&<div style={styles.message}><a style={{color:'#fca5a5'}} href={`/events/${eventId}/tickets?ticket_payment=success&order=${savedOrderId}`}>Check saved order #{savedOrderId}</a><p>Check this order before submitting another payment.</p></div>}
        <form
          onSubmit={purchaseTickets}
        >
          <div
            style={styles.ticketGrid}
          >
            {(
              data.ticket_types || []
            )
              .filter(
                (ticket) =>
                  Number(
                    ticket.price_cents || 0
                  ) > 0
              )
              .map((ticket) => (
              <div
                key={ticket.id}
                style={styles.ticket}
              >
                <h2>{ticket.name}</h2>

                <div
                  style={
                    styles.price
                  }
                >
                  {money(
                    ticket.price_cents
                  )}
                </div>

                <label>
                  Quantity
                </label>

                <select
                  value={
                    quantities[
                      ticket.id
                    ] || 0
                  }
                  onChange={(e) =>
                    setQuantities(
                      (old) => ({
                        ...old,
                        [ticket.id]:
                          Number(
                            e.target
                              .value
                          ),
                      })
                    )
                  }
                  style={
                    styles.input
                  }
                >
                  {[0, 1, 2, 3, 4, 5, 6, 7, 8].map(
                    (qty) => (
                      <option
                        key={qty}
                        value={qty}
                      >
                        {qty}
                      </option>
                    )
                  )}
                </select>
              </div>
            ))}
          </div>

          <div style={styles.form}>
            <h2>
              Buyer Information
            </h2>

            <input
              style={styles.input}
              placeholder="Full name"
              value={buyerName}
              onChange={(e) =>
                setBuyerName(
                  e.target.value
                )
              }
            />

            <input
              style={styles.input}
              type="email"
              placeholder="Email"
              value={buyerEmail}
              onChange={(e) =>
                setBuyerEmail(
                  e.target.value
                )
              }
            />

            <input
              style={styles.input}
              type="tel"
              placeholder="Mobile phone for ticket text (optional, +1...)"
              value={buyerPhone}
              onChange={(e) =>
                setBuyerPhone(
                  e.target.value
                )
              }
            />

            <label style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
              <input type="checkbox" checked={ticketSmsConsent}
                onChange={(e) => setTicketSmsConsent(e.target.checked)} />
              <span>I agree to receive TNG Boxing text messages about this ticket purchase, including my QR ticket link and delivery updates. Message frequency varies. Message and data rates may apply. Reply STOP to opt out. Consent is optional and is not a condition of purchase.</span>
            </label>

            <p>Review our <a style={{ color: "#fca5a5", textDecoration: "underline" }} href="/ticket-privacy.html" target="_blank" rel="noopener noreferrer">Ticket Privacy Notice</a> and <a style={{ color: "#fca5a5", textDecoration: "underline" }} href="/ticket-terms.html" target="_blank" rel="noopener noreferrer">Ticket Terms</a>. For help: <a style={{ color: "#fca5a5", textDecoration: "underline" }} href="mailto:marketing@tngboxinggym.com">marketing@tngboxinggym.com</a> or <a style={{ color: "#fca5a5", textDecoration: "underline" }} href="tel:+14059595823">405-959-5823</a>.</p>

            <div style={styles.total}>
              Total: {money(total)}
            </div>

            <button
              disabled={
                submitting || total <= 0
              }
              style={styles.buyButton}
            >
              {submitting
                ? "Opening Clover..."
                : `Continue to Clover - ${money(total)}`}
            </button>

            <div
              style={
                styles.secureText
              }
            >
              Complete your payment on Clover to receive your QR tickets. Saving this order alone does not confirm payment.
            </div>
          </div>
        </form>
      </section>
    </main>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    background:
      "linear-gradient(180deg,#050505,#151515)",
    color: "white",
    padding: "24px 14px 60px",
    fontFamily:
      "Inter,Arial,sans-serif",
  },

  container: {
    width: "100%",
    maxWidth: 1000,
    margin: "0 auto",
  },

  center: {
    minHeight: "100vh",
    display: "grid",
    placeItems: "center",
    fontFamily:
      "Inter,Arial,sans-serif",
  },

  logo: {
    color: "#e31b23",
    fontWeight: 1000,
    letterSpacing: 2,
    marginBottom: 10,
  },

  title: {
    fontSize: "clamp(32px,7vw,58px)",
    lineHeight: 1,
    margin: "0 0 10px",
  },

  eventInfo: {
    color: "#ccc",
    marginBottom: 20,
  },

  seller: {
    background: "#241214",
    border:
      "1px solid #e31b23",
    borderRadius: 10,
    padding: 12,
    marginBottom: 22,
  },

  ticketGrid: {
    display: "grid",
    gridTemplateColumns:
      "repeat(auto-fit,minmax(230px,1fr))",
    gap: 16,
  },

  ticket: {
    background: "white",
    color: "#111",
    borderRadius: 14,
    padding: 20,
    textAlign: "center",
  },

  price: {
    fontSize: 30,
    fontWeight: 900,
    marginBottom: 14,
  },

  form: {
    maxWidth: 620,
    margin: "28px auto 0",
    background: "#1d1d1d",
    padding: 24,
    borderRadius: 14,
  },

  input: {
    width: "100%",
    padding: 13,
    fontSize: 16,
    marginTop: 8,
    marginBottom: 12,
    borderRadius: 8,
    border:
      "1px solid #bbb",
    boxSizing: "border-box",
  },

  total: {
    fontSize: 28,
    fontWeight: 900,
    margin:
      "16px 0",
  },

  buyButton: {
    width: "100%",
    border: 0,
    borderRadius: 10,
    padding: 16,
    background: "#d71920",
    color: "white",
    fontWeight: 900,
    fontSize: 18,
    cursor: "pointer",
  },

  secureText: {
    textAlign: "center",
    color: "#aaa",
    marginTop: 12,
  },

  message: {
    background: "#333",
    padding: 12,
    borderRadius: 8,
    marginBottom: 16,
  },

  error: {
    background: "#5b1111",
    padding: 12,
    borderRadius: 8,
    marginBottom: 16,
  },

  success: {
    background: "#146c2e",
    padding: 14,
    borderRadius: 8,
    marginBottom: 10,
  },

  receipt: {
    marginBottom: 20,
  },
};

