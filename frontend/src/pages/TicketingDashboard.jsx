import FighterPackagePanel from "../components/tickets/FighterPackagePanel.jsx";
import PartnershipCampaignPanel from '../components/tickets/PartnershipCampaignPanel.jsx';
import {publicTicketUrl} from '../services/ticketLinks';
import MediaPassPanel from '../components/tickets/MediaPassPanel.jsx';
import {CommissionReportPanel} from '../components/tickets/CommissionReports.jsx';
import SellerSalesControls from "../components/tickets/SellerSalesControls.jsx";
import React, { useEffect, useState } from "react";
import EventTicketSales from "./EventTicketSales.jsx";
import PaperTicketPanel from "../components/tickets/PaperTicketPanel.jsx";
import TicketRecoveryPanel from "../components/tickets/TicketRecoveryPanel.jsx";
import TicketDoorScanner from "../components/tickets/TicketDoorScanner.jsx";

const API_BASE = (import.meta.env.VITE_API_URL || "https://sea-lion-app-2-gxyfr.ondigitalocean.app").replace(/\/$/, "");

const API = API_BASE;

function authHeaders() {
  const token = localStorage.getItem("token");

  return {
    Authorization: `Bearer ${token}`,
  };
}

function money(cents) {
  return `$${((Number(cents) || 0) / 100).toFixed(2)}`;
}

export default function TicketingDashboard({ eventId, event: selectedEvent }) {
  const [summary, setSummary] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [sellerQr, setSellerQr] = useState(null);
  const [sellerQrOpen, setSellerQrOpen] = useState(false);
  const [sellerActionMessage, setSellerActionMessage] = useState("");

  const [activatingAllFighters, setActivatingAllFighters] =
    useState(false);
const [ticketTypes, setTicketTypes] = useState([]);
  const [ticketPriceMessage, setTicketPriceMessage] = useState("");
  const [savingTicketTypeId, setSavingTicketTypeId] = useState(null);
  const [creatingTicketType, setCreatingTicketType] = useState(false);
  const [newTicketType, setNewTicketType] = useState({
    name: "",
    price: "",
    inventory: "",
  });

  async function loadSummary(selectedEventId = eventId) {
    if (!selectedEventId) return;

    try {
      const response = await fetch(
        `${API}/api/ticketing/events/${selectedEventId}/report`,
        {
          headers: authHeaders(),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not load ticket report");
      }

      setSummary(data);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function loadTicketTypes(selectedEventId = eventId) {
    if (!selectedEventId) {
      setTicketTypes([]);
      return;
    }

    try {
      const response = await fetch(
        `${API}/api/ticketing/events/${selectedEventId}/ticket-types`,
        {
          headers: authHeaders(),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not load ticket prices"
        );
      }

      setTicketTypes(
        (Array.isArray(data) ? data : []).map((ticket) => ({
          ...ticket,
          price_display: (
            (Number(ticket.price_cents) || 0) / 100
          ).toFixed(2),
          inventory_display:
            ticket.inventory === null ||
            ticket.inventory === undefined
              ? ""
              : String(ticket.inventory),
        }))
      );
    } catch (error) {
      setTicketPriceMessage(error.message);
    }
  }

  function updateTicketTypeField(ticketId, field, value) {
    setTicketTypes((current) =>
      current.map((ticket) =>
        ticket.id === ticketId
          ? {
              ...ticket,
              [field]: value,
            }
          : ticket
      )
    );
  }

  async function createTicketType() {
    if (!eventId) return;

    const name = newTicketType.name.trim();
    const price = Number(newTicketType.price);

    if (!name) {
      setTicketPriceMessage("Enter a ticket type name.");
      return;
    }

    if (!Number.isFinite(price) || price < 0) {
      setTicketPriceMessage("Enter a valid ticket price.");
      return;
    }

    const inventoryText = String(
      newTicketType.inventory || ""
    ).trim();

    let inventory = null;

    if (inventoryText !== "") {
      inventory = Number(inventoryText);

      if (
        !Number.isInteger(inventory) ||
        inventory < 0
      ) {
        setTicketPriceMessage(
          "Inventory must be a whole number."
        );
        return;
      }
    }

    try {
      setCreatingTicketType(true);
      setTicketPriceMessage("");

      const response = await fetch(
        `${API}/api/ticketing/events/${eventId}/ticket-types`,
        {
          method: "POST",
          headers: {
            ...authHeaders(),
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name,
            price_cents: Math.round(price * 100),
            inventory,
            commission_type: "percent",
            commission_value: 20,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not create ticket type"
        );
      }

      setNewTicketType({
        name: "",
        price: "",
        inventory: "",
      });

      setTicketPriceMessage(
        `${name} created successfully.`
      );

      await loadTicketTypes(eventId);
    } catch (error) {
      setTicketPriceMessage(
        error.message || "Could not create ticket type"
      );
    } finally {
      setCreatingTicketType(false);
    }
  }

  async function saveTicketType(ticket) {
    if (!eventId) return;

    const price = Number(ticket.price_display);

    if (!Number.isFinite(price) || price < 0) {
      setTicketPriceMessage(
        `Enter a valid price for ${ticket.name}.`
      );
      return;
    }

    const inventoryText = String(
      ticket.inventory_display ?? ""
    ).trim();

    let inventory = null;

    if (inventoryText !== "") {
      inventory = Number(inventoryText);

      if (
        !Number.isInteger(inventory) ||
        inventory < 0
      ) {
        setTicketPriceMessage(
          `Enter a valid inventory for ${ticket.name}.`
        );
        return;
      }
    }

    try {
      setSavingTicketTypeId(ticket.id);
      setTicketPriceMessage("");

      const response = await fetch(
        `${API}/api/ticketing/events/${eventId}/ticket-types/${ticket.id}`,
        {
          method: "PATCH",
          headers: {
            ...authHeaders(),
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            price_cents: Math.round(price * 100),
            inventory,
            active: Boolean(ticket.active),
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not update ticket type"
        );
      }

      setTicketPriceMessage(
        `${ticket.name} updated successfully.`
      );

      await loadTicketTypes(eventId);
    } catch (error) {
      setTicketPriceMessage(error.message);
    } finally {
      setSavingTicketTypeId(null);
    }
  }

  async function downloadReport(path, filename, preview = false) {
    const previewWindow = preview ? window.open("about:blank", "_blank") : null;
    if (previewWindow) previewWindow.opener = null;
    try {
      setBusy(true);
      setMessage("");

      if (preview && !previewWindow) throw new Error("Allow popups to view and print the PDF.");
      const response = await fetch(`${API}${path}`, {
        headers: authHeaders(),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Download failed");
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);

      if (previewWindow) {
        previewWindow.location.href = url;
      } else {
        const a = document.createElement("a");
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
      }

      window.setTimeout(() => window.URL.revokeObjectURL(url), 60_000);
    } catch (error) {
      previewWindow?.close();
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  async function emailSellerReports() {
    if (!eventId) return;

    try {
      setBusy(true);
      setMessage("");

      const response = await fetch(
        `${API}/api/ticketing/events/${eventId}/email-seller-reports`,
        {
          method: "POST",
          headers: authHeaders(),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not email reports");
      }

      const sent =
        data.reports?.filter((item) => item.status === "sent").length || 0;

      setMessage(`${sent} seller report(s) emailed successfully.`);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    if (eventId) {
      loadSummary(eventId);
      loadTicketTypes(eventId);
    } else {
      setTicketTypes([]);
    }
  }, [eventId]);


  async function loadSellerQr(seller) {
    try {
      setSellerActionMessage("");

      const response = await fetch(
        `${API}/api/ticketing/events/${eventId}/sellers/${seller.seller_id}/qr`,
        {
          headers: authHeaders(),
        }
      );

      const body = await response.json();

      if (!response.ok) {
        throw new Error(
          body.detail || "Could not load seller QR."
        );
      }

      setSellerQr({
        ...body,
        display_name: seller.display_name,
      });
      setSellerQrOpen(true);
    } catch (error) {
      setSellerActionMessage(
        error.message || "Could not load seller QR."
      );
    }
  }

  function sellerTicketUrl(seller) {
    return publicTicketUrl(eventId,seller.public_code);
  }

  async function copySellerLink(seller) {
    const url = sellerTicketUrl(seller);

    try {
      await navigator.clipboard.writeText(url);
      setSellerActionMessage(
        `Ticket link copied for ${seller.display_name}.`
      );
    } catch {
      setSellerActionMessage("Could not copy ticket link.");
    }
  }

  async function emailSellerLink(seller) {
    const sellerEmail = String(seller?.email || "").trim();

    if (!sellerEmail) {
      setSellerActionMessage(
        `${seller?.display_name || "This fighter"} does not have an email address saved. Add an email to the fighter profile, then refresh Ticket Sales.`
      );
      return;
    }

    try {
      setSellerActionMessage("");

      const response = await fetch(
        `${API}/api/ticketing/events/${eventId}/sellers/${seller.seller_id}/email-link`,
        {
          method: "POST",
          headers: authHeaders(),
        }
      );

      const body = await response.json();

      if (!response.ok) {
        throw new Error(
          body.detail || "Could not email ticket link."
        );
      }

      setSellerActionMessage(
        `Ticket link and QR emailed to ${body.email}.`
      );
    } catch (error) {
      setSellerActionMessage(
        error.message || "Could not email ticket link."
      );
    }
  }

  async function activateAllFighterTickets() {
    if (!eventId || activatingAllFighters) return;

    const confirmed = window.confirm(
      "Activate ticket sales for every fighter currently on this fight card?"
    );

    if (!confirmed) return;

    try {
      setActivatingAllFighters(true);
      setSellerActionMessage("");

      const response = await fetch(
        `${API}/api/ticketing/events/${eventId}/enable-all-fighter-ticket-sales`,
        {
          method: "POST",
          headers: authHeaders(),
        }
      );

      const body = await response.json();

      if (!response.ok) {
        throw new Error(
          body.detail ||
            "Could not activate fighter ticket sales."
        );
      }

      setSellerActionMessage(
        body.message || "Fighter ticket sales activated."
      );

      await loadSummary(eventId);
    } catch (error) {
      setSellerActionMessage(
        error.message ||
          "Could not activate fighter ticket sales."
      );
    } finally {
      setActivatingAllFighters(false);
    }
  }


  return (
    <div
      style={{
        padding: 24,
        maxWidth: 1400,
        margin: "0 auto",
      }}
    >
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ marginBottom: 6 }}>Event Ticket Sales</h1>
        {eventId && <FighterPackagePanel key={`packages-${eventId}`} eventId={eventId} sellers={summary?.sellers || []} ticketTypes={ticketTypes} onChanged={() => Promise.all([loadSummary(eventId),loadTicketTypes(eventId)])}/>}

        <div style={{ color: "#666" }}>
          Live sales, fighter commissions, ticket scanning and post-event
          reports.
        </div>

        {eventId && (
          <div
            style={{
              marginTop: 16,
              padding: 16,
              border: "1px solid #ddd",
              borderRadius: 12,
              background: "#fafafa",
              display: "flex",
              gap: 14,
              alignItems: "center",
              justifyContent: "space-between",
              flexWrap: "wrap",
            }}
          >
            <div>
              <div
                style={{
                  fontWeight: 900,
                  marginBottom: 4,
                }}
              >
                Fighter Ticket Sales
              </div>

              <div
                style={{
                  color: "#666",
                  fontSize: 14,
                }}
              >
                Personal ticket links are created automatically when a bout is made.
                Configure event ticket prices below. Use repair for missing links. Paused sellers stay paused.
              </div>
            </div>

            <button
              type="button"
              onClick={activateAllFighterTickets}
              disabled={activatingAllFighters}
              style={{
                background: "#d71920",
                color: "#fff",
                border: 0,
                borderRadius: 9,
                padding: "11px 18px",
                fontWeight: 900,
                cursor: activatingAllFighters
                  ? "not-allowed"
                  : "pointer",
                opacity: activatingAllFighters ? 0.65 : 1,
              }}
            >
              {activatingAllFighters
                ? "Checking links..."
                : "Repair Fighter Ticket Links"}
            </button>
          </div>
        )}
      </div>

      {message && (
        <div
          style={{
            padding: 12,
            border: "1px solid #ccc",
            borderRadius: 8,
            marginBottom: 16,
          }}
        >
          {message}
        </div>
      )}

      <div
        style={{
          display: "flex",
          gap: 12,
          flexWrap: "wrap",
          alignItems: "center",
          marginBottom: 24,
        }}
      >
        <strong>{selectedEvent?.name || "Event"}</strong>

        <button
          onClick={() => loadSummary()}
          disabled={!eventId || busy}
          style={{ padding: "12px 18px" }}
        >
          Refresh
        </button>

        <button
          disabled={!eventId || busy}
          onClick={() =>
            downloadReport(
              `/api/ticketing/events/${eventId}/report.pdf`,
              `tng_event_${eventId}_master_report.pdf`
            )
          }
          style={{ padding: "12px 18px" }}
        >
          Export all sales PDF
        </button>

        <button
          disabled={!eventId || busy}
          onClick={() =>
            downloadReport(
              `/api/ticketing/events/${eventId}/report.csv`,
              `tng_event_${eventId}_ticket_report.csv`
            )
          }
          style={{ padding: "12px 18px" }}
        >
          Export all sales CSV
        </button>

        <button
          disabled={!eventId || busy}
          onClick={emailSellerReports}
          style={{ padding: "12px 18px" }}
        >
          Email Seller Reports
        </button>
      </div>

      {eventId && <PartnershipCampaignPanel key={`partners-${eventId}`} eventId={eventId}/>}
      {eventId && <MediaPassPanel key={`media-${eventId}`} eventId={eventId}/>}
      {eventId && <CommissionReportPanel key={eventId} eventId={eventId}/>}
      {eventId && summary?.state_athletic_commission && <section aria-label="Oklahoma State Athletic Commission" style={{ marginTop: 24, padding: 22, border: '1px solid #d71920', borderRadius: 12, background: '#fff8f8' }}>
        <h2 style={{ marginTop: 0 }}>Oklahoma State Athletic Commission — 5%, $450 minimum</h2>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 32 }}>
          <div>Recorded paid ticket gross<strong style={{ display: 'block', fontSize: 24 }}>{money(summary.state_athletic_commission.paid_ticket_gross_cents)}</strong></div>
          <div>Calculated commission amount<strong style={{ display: 'block', fontSize: 32, color: '#c91c28' }}>{money(summary.state_athletic_commission.state_commission_cents)}</strong></div>
          <div>Paid tickets<strong style={{ display: 'block', fontSize: 24 }}>{summary.state_athletic_commission.paid_ticket_quantity}</strong></div>
        </div>
        <p>{summary.state_athletic_commission.basis}</p>
        <p>Unpaid orders: {summary.state_athletic_commission.unpaid_orders} · Paper tickets awaiting sales reconciliation: {summary.state_athletic_commission.unreconciled_paper_tickets} · Partial refund orders to review: {summary.state_athletic_commission.partial_refund_orders} · Paid orders with ticket issuance mismatch: {summary.state_athletic_commission.paid_orders_missing_tickets}</p>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
          <button disabled={busy} onClick={() => downloadReport(`/api/ticketing/events/${eventId}/report.pdf`, `tng_event_${eventId}_master_report.pdf`, true)}>View / print PDF</button>
          <button disabled={busy} onClick={() => downloadReport(`/api/ticketing/events/${eventId}/report.pdf`, `tng_event_${eventId}_master_report.pdf`)}>Download PDF</button>
          <button disabled={busy} onClick={() => downloadReport(`/api/ticketing/events/${eventId}/report.csv`, `tng_event_${eventId}_ticket_report.csv`)}>Download CSV</button>
        </div>
        <p style={{ color: '#666', fontSize: 13 }}>Exports include event totals, seller totals, order records, ticket ledger and unrecorded paper stock. Attach the downloaded file to your commission email. No payment or email is sent by these buttons.</p>
      </section>}

      {eventId && (
        <div
          style={{
            marginTop: 22,
            marginBottom: 24,
            padding: 20,
            border: "1px solid #ddd",
            borderRadius: 12,
            background: "#fafafa",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: 12,
              flexWrap: "wrap",
              marginBottom: 16,
            }}
          >
            <div>
              <h2 style={{ margin: 0 }}>
                Ticket Prices
              </h2>

              <div
                style={{
                  marginTop: 4,
                  color: "#666",
                  fontSize: 14,
                }}
              >
                Changes apply to new ticket purchases.
                Previously sold tickets keep their original price.
              </div>
            </div>

            <button
              type="button"
              onClick={() => loadTicketTypes(eventId)}
              disabled={!eventId}
            >
              Refresh Prices
            </button>
          </div>

          <div
            style={{
              marginBottom: 18,
              padding: 16,
              borderRadius: 10,
              border: "1px solid #ddd",
              background: "#fff",
            }}
          >
            <h3 style={{ marginTop: 0 }}>
              Add Ticket Type
            </h3>

            <div
              style={{
                display: "flex",
                gap: 12,
                flexWrap: "wrap",
                alignItems: "end",
              }}
            >
              <div>
                <label
                  style={{
                    display: "block",
                    fontSize: 13,
                    fontWeight: 700,
                    marginBottom: 5,
                  }}
                >
                  Ticket Name
                </label>

                <input
                  type="text"
                  placeholder="General Admission"
                  value={newTicketType.name}
                  onChange={(e) =>
                    setNewTicketType((old) => ({
                      ...old,
                      name: e.target.value,
                    }))
                  }
                  style={{
                    padding: 9,
                    minWidth: 200,
                  }}
                />
              </div>

              <div>
                <label
                  style={{
                    display: "block",
                    fontSize: 13,
                    fontWeight: 700,
                    marginBottom: 5,
                  }}
                >
                  Price
                </label>

                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 4,
                  }}
                >
                  <span>$</span>

                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    placeholder="40.00"
                    value={newTicketType.price}
                    onChange={(e) =>
                      setNewTicketType((old) => ({
                        ...old,
                        price: e.target.value,
                      }))
                    }
                    style={{
                      padding: 9,
                      width: 110,
                    }}
                  />
                </div>
              </div>

              <div>
                <label
                  style={{
                    display: "block",
                    fontSize: 13,
                    fontWeight: 700,
                    marginBottom: 5,
                  }}
                >
                  Inventory
                </label>

                <input
                  type="number"
                  min="0"
                  step="1"
                  placeholder="Unlimited"
                  value={newTicketType.inventory}
                  onChange={(e) =>
                    setNewTicketType((old) => ({
                      ...old,
                      inventory: e.target.value,
                    }))
                  }
                  style={{
                    padding: 9,
                    width: 120,
                  }}
                />

                <div
                  style={{
                    fontSize: 11,
                    color: "#777",
                    marginTop: 3,
                  }}
                >
                  Leave blank for unlimited
                </div>
              </div>

              <button
                type="button"
                onClick={createTicketType}
                disabled={creatingTicketType}
                style={{
                  background: "#d71920",
                  color: "#fff",
                  border: 0,
                  borderRadius: 8,
                  padding: "10px 18px",
                  fontWeight: 800,
                  cursor: "pointer",
                }}
              >
                {creatingTicketType
                  ? "Creating..."
                  : "+ Add Ticket"}
              </button>
            </div>
          </div>

          {ticketPriceMessage && (
            <div
              style={{
                marginBottom: 14,
                padding: 10,
                borderRadius: 8,
                background: "#fff",
                border: "1px solid #ddd",
              }}
            >
              {ticketPriceMessage}
            </div>
          )}

          {ticketTypes.length === 0 ? (
            <div style={{ color: "#666" }}>
              No ticket types have been created for this event yet.
            </div>
          ) : (
            <div style={{ overflowX: "auto" }}>
              <table
                width="100%"
                cellPadding="10"
                style={{
                  borderCollapse: "collapse",
                  background: "#fff",
                }}
              >
                <thead>
                  <tr
                    style={{
                      borderBottom: "1px solid #ddd",
                    }}
                  >
                    <th align="left">
                      Ticket Type
                    </th>

                    <th align="left">
                      Price
                    </th>

                    <th align="left">
                      Inventory
                    </th>

                    <th align="center">
                      On Sale
                    </th>

                    <th align="center">
                      Action
                    </th>
                  </tr>
                </thead>

                <tbody>
                  {ticketTypes.map((ticket) => (
                    <tr
                      key={ticket.id}
                      style={{
                        borderBottom:
                          "1px solid #eee",
                      }}
                    >
                      <td>
                        <strong>
                          {ticket.name}
                        </strong>

                        <div
                          style={{
                            fontSize: 12,
                            color: "#777",
                            marginTop: 3,
                          }}
                        >
                          Commission:{" "}
                          {ticket.commission_type === "percent"
                            ? `${ticket.commission_value}%`
                            : ticket.commission_type === "flat"
                            ? `$${Number(
                                ticket.commission_value || 0
                              ).toFixed(2)}`
                            : "None"}
                        </div>
                      </td>

                      <td>
                        <div
                          style={{
                            display: "flex",
                            alignItems: "center",
                            gap: 4,
                          }}
                        >
                          <span>$</span>

                          <input
                            type="number"
                            min="0"
                            step="0.01"
                            value={
                              ticket.price_display
                            }
                            onChange={(e) =>
                              updateTicketTypeField(
                                ticket.id,
                                "price_display",
                                e.target.value
                              )
                            }
                            style={{
                              width: 95,
                              padding: 8,
                            }}
                          />
                        </div>
                      </td>

                      <td>
                        <input
                          type="number"
                          min="0"
                          step="1"
                          placeholder="Unlimited"
                          value={
                            ticket.inventory_display
                          }
                          onChange={(e) =>
                            updateTicketTypeField(
                              ticket.id,
                              "inventory_display",
                              e.target.value
                            )
                          }
                          style={{
                            width: 110,
                            padding: 8,
                          }}
                        />

                        <div
                          style={{
                            fontSize: 11,
                            color: "#777",
                            marginTop: 3,
                          }}
                        >
                          Blank = unlimited
                        </div>
                      </td>

                      <td align="center">
                        <label
                          style={{
                            display: "inline-flex",
                            alignItems: "center",
                            gap: 6,
                            cursor: "pointer",
                          }}
                        >
                          <input
                            type="checkbox"
                            checked={Boolean(
                              ticket.active
                            )}
                            onChange={(e) =>
                              updateTicketTypeField(
                                ticket.id,
                                "active",
                                e.target.checked
                              )
                            }
                          />

                          {ticket.active
                            ? "Active"
                            : "Off"}
                        </label>
                      </td>

                      <td align="center">
                        <button
                          type="button"
                          disabled={
                            savingTicketTypeId ===
                            ticket.id
                          }
                          onClick={() =>
                            saveTicketType(ticket)
                          }
                          style={{
                            background: "#d71920",
                            color: "#fff",
                            border: 0,
                            borderRadius: 7,
                            padding: "9px 14px",
                            fontWeight: 700,
                            cursor: "pointer",
                          }}
                        >
                          {savingTicketTypeId ===
                          ticket.id
                            ? "Saving..."
                            : "Save"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {selectedEvent && (
        <div style={{ marginBottom: 18 }}>
          <strong>{selectedEvent.name}</strong>
          {selectedEvent.venue && <> — {selectedEvent.venue}</>}
        </div>
      )}

      {summary && (
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))",
            gap: 14,
            marginBottom: 30,
          }}
        >
          <div style={cardStyle}>
            <div style={labelStyle}>Tickets Sold</div>
            <div style={valueStyle}>{summary.tickets_sold || 0}</div>
          </div>

          <div style={cardStyle}>
            <div style={labelStyle}>Checked In</div>
            <div style={valueStyle}>{summary.tickets_scanned || 0}</div>
          </div>

          <div style={cardStyle}>
            <div style={labelStyle}>Gross Sales</div>
            <div style={valueStyle}>
              {money(summary.gross_sales_cents)}
            </div>
          </div>

          <div style={cardStyle}>
            <div style={labelStyle}>Commission Owed</div>
            <div style={valueStyle}>
              {money(summary.commission_cents)}
            </div>
          </div>
        </div>
      )}

      {eventId && (
        <>
          <SellerSalesControls key={`sales-${eventId}`} eventId={eventId} sellers={summary?.sellers || []} onChanged={() => loadSummary(eventId)} />

          <TicketRecoveryPanel key={eventId} eventId={eventId} onChanged={() => loadSummary(eventId)} />

          <PaperTicketPanel key={`paper-${eventId}`} eventId={eventId} event={selectedEvent} sellers={summary?.sellers || []} ticketTypes={ticketTypes} onChanged={() => Promise.all([loadSummary(eventId),loadTicketTypes(eventId)])} />

          <EventTicketSales eventId={eventId} />

          <TicketDoorScanner key={`door-${eventId}`} eventId={eventId} />

          <div style={{ marginTop: 30 }}>
            <h2>Seller Reports</h2>

            <div style={{ overflowX: "auto" }}>
              <table
                width="100%"
                cellPadding="10"
                style={{ borderCollapse: "collapse" }}
              >
                <thead>
                  <tr>
                    <th align="left">Seller</th>
                    <th>Tickets</th>
                    <th>Gross</th>
                    <th>Commission</th>
                    <th>Reports</th>
                    <th>Ticket Link / QR</th>
                  </tr>
                </thead>

                <tbody>
                  {(summary?.sellers || []).map((seller) => (
                    <tr key={seller.seller_id}>
                      <td>{seller.display_name}</td>

                      <td align="center">
                        {seller.tickets_sold}
                      </td>

                      <td align="center">
                        {money(seller.gross_sales_cents)}
                      </td>

                      <td align="center">
                        <strong>
                          {money(seller.commission_cents)}
                        </strong>
                      </td>

                      <td align="center">
                        <button
                          onClick={() =>
                            downloadReport(
                              `/api/ticketing/events/${eventId}/sellers/${seller.seller_id}/report.pdf`,
                              `seller_${seller.seller_id}_report.pdf`
                            )
                          }
                        >
                          PDF
                        </button>

                        {" "}

                        <button
                          onClick={() =>
                            downloadReport(
                              `/api/ticketing/events/${eventId}/sellers/${seller.seller_id}/report.csv`,
                              `seller_${seller.seller_id}_report.csv`
                            )
                          }
                        >
                          CSV
                        </button>
                      </td>

                      <td align="center">
                        <div
                          style={{
                            display: "flex",
                            gap: 6,
                            flexWrap: "wrap",
                            justifyContent: "center",
                          }}
                        >
                          <button
                            type="button"
                            onClick={() => loadSellerQr(seller)}
                          >
                            View QR
                          </button>

                          <button
                            type="button"
                            onClick={() => copySellerLink(seller)}
                          >
                            Copy Link
                          </button>

                          <button
                            type="button"
                            onClick={() =>
                              window.open(
                                sellerTicketUrl(seller),
                                "_blank"
                              )
                            }
                          >
                            Open Page
                          </button>

                          <button
                            type="button"
                            disabled={!String(seller?.email || "").trim()}
                            title={
                              String(seller?.email || "").trim()
                                ? `Send ticket link to ${seller.email}`
                                : "No email saved for this fighter"
                            }
                            onClick={() => emailSellerLink(seller)}
                            style={{
                              opacity: String(seller?.email || "").trim()
                                ? 1
                                : 0.5,
                              cursor: String(seller?.email || "").trim()
                                ? "pointer"
                                : "not-allowed",
                            }}
                          >
                            {String(seller?.email || "").trim()
                              ? "Email Fighter"
                              : "No Email"}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
      {sellerActionMessage && (
        <div
          style={{
            marginTop: 16,
            padding: 12,
            background: "#f5f5f5",
            borderRadius: 8,
          }}
        >
          {sellerActionMessage}
        </div>
      )}

      {sellerQrOpen && sellerQr && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(0,0,0,.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 9999,
            padding: 20,
          }}
          onClick={() => setSellerQrOpen(false)}
        >
          <div
            style={{
              background: "white",
              borderRadius: 14,
              padding: 24,
              width: "100%",
              maxWidth: 440,
              textAlign: "center",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <h2 style={{ marginTop: 0 }}>
              {sellerQr.display_name || sellerQr.name}
            </h2>

            <p>Personal Ticket Sales QR</p>

            {sellerQr.qr_png_base64 && (
              <img
                src={
                  "data:image/png;base64," +
                  sellerQr.qr_png_base64
                }
                alt="Seller ticket QR"
                width="260"
                height="260"
                style={{ maxWidth: "100%" }}
              />
            )}

            <div
              style={{
                marginTop: 12,
                wordBreak: "break-all",
                fontSize: 13,
              }}
            >
              {sellerQr.url}
            </div>

            <div
              style={{
                marginTop: 18,
                display: "flex",
                gap: 8,
                justifyContent: "center",
                flexWrap: "wrap",
              }}
            >
              <button
                type="button"
                onClick={() =>
                  navigator.clipboard.writeText(sellerQr.url)
                }
              >
                Copy Link
              </button>

              <button
                type="button"
                onClick={() =>
                  window.open(sellerQr.url, "_blank")
                }
              >
                Open Ticket Page
              </button>

              <button
                type="button"
                onClick={() => setSellerQrOpen(false)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

const cardStyle = {
  border: "1px solid #ddd",
  borderRadius: 10,
  padding: 18,
  background: "#fff",
};

const labelStyle = {
  fontSize: 13,
  color: "#666",
  marginBottom: 6,
};

const valueStyle = {
  fontSize: 28,
  fontWeight: 800,
};
