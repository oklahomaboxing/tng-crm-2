export function buildOfficialContractHtml(contract) {
  let templateSections = {};

  try {
    templateSections =
      typeof contract.template_snapshot === "string" &&
      contract.template_snapshot
        ? JSON.parse(contract.template_snapshot)
        : {};
  } catch {
    templateSections = {};
  }

  const renderClause = (text, values) => {
    let result = String(text || "");

    Object.entries(values).forEach(([key, value]) => {
      result = result.replaceAll(
        `{{${key}}}`,
        String(value ?? "")
      );
    });

    return result;
  };
  const money = (value) =>
    Number(value || 0).toLocaleString(
      "en-US",
      {
        minimumFractionDigits: 0,
        maximumFractionDigits: 2,
      }
    );

  const eventDate = contract.event_date || "";

  const safe = (value) =>
    String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;");

  const deductions=contract.deduction_summary;
  const deductionRows=deductions ? `${deductions.base_deductions_cents ? `<div>Existing contract deductions: $${money(deductions.base_deductions_cents/100)}</div>` : ''}${deductions.items.map(i=>`<div>${safe(i.label)}: $${money(i.amount_cents/100)}</div>`).join('')}<div><b>Total deductions: $${money(deductions.total_deductions_cents/100)}</b></div>` : '';
  const review=deductions?.signed_terms_locked;
  return `
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8" />
<title>${safe(contract.boxer_name)} Contract</title>

<style>
  @page {
    size: letter;
    margin: 0.30in;
  }

  body {
    font-family: "Times New Roman", serif;
    color: #000;
    max-width: 8.5in;
    margin: 0 auto;
    font-size: 9px;
    line-height: 1.08;
  }

  h1 {
    text-align: center;
    font-size: 13px;
    margin: 0 0 4px;
  }

  h2 {
    text-align: center;
    font-size: 12px;
    margin: 0 0 5px;
  }

  .contract-date {
    margin-bottom: 6px;
  }

  .info-box {
    border: 1px solid #111;
    display: grid;
    grid-template-columns: 1fr 1fr;
    margin-bottom: 5px;
  }

  .info-col {
    padding: 4px;
    min-height: 72px;
  }

  .info-col + .info-col {
    border-left: 1px solid #111;
  }

  .label {
    font-weight: bold;
  }

  p {
    margin: 3px 0;
  }

  .initials {
    border: 1px solid #111;
    text-align: center;
    font-weight: bold;
    padding: 3px;
    margin: 3px 0 4px;
  }

  .signature-row {
    display: grid;
    grid-template-columns: 1.2fr 1fr;
    gap: 20px;
    margin-top: 28px;
  }

  .line {
    display: inline-block;
    min-width: 170px;
    border-bottom: 1px solid #111;
  }

  .print-bar {
    margin-bottom: 18px;
    text-align: right;
  }

  .print-bar button {
    padding: 8px 14px;
    font-weight: bold;
  }

  @media print {
    .print-bar {
      display: none;
    }
  }
</style>
</head>

<body>
${review ? '<p><b>PAYOUT REVIEW COPY — RECORDED DEDUCTIONS</b><br>This copy does not amend a sent or signed agreement or reproduce its signatures. Download the original signed contract separately.</p>' : ''}

<div class="print-bar">
  <button onclick="window.print()">
    Print / Save PDF
  </button>
</div>

<h1>OKLAHOMA STATE ATHLETIC COMMISSION</h1>
<h2>PROFESSIONAL BOXING CONTRACT REPORT</h2>

<div class="contract-date">
  Date the contract for this event is entered into:
  <b>${safe(contract.contract_date)}</b>
</div>

<div class="info-box">

  <div class="info-col">
    <div class="label">Boxer&rsquo;s Information:</div>
    <br />

    Name:
    <b>${safe(contract.boxer_name)}</b>
    <br />

    Federal ID Number:
    <b>${safe(contract.boxer_federal_id)}</b>
    <br /><br />

    Address:
    ${safe(contract.boxer_address)}
    <br /><br />

    Telephone:
    ${safe(contract.boxer_phone)}
  </div>

  <div class="info-col">
    <div class="label">Promoter&rsquo;s Information:</div>
    <br />

    Name:
    ${safe(contract.promoter_name)}
    <br />

    Address:
    ${safe(contract.promoter_address)}
    <br />

    Telephone:
    ${safe(contract.promoter_phone)}
  </div>

</div>

<p>
Boxer agrees to participate in a
<b>${safe(contract.rounds)}</b> round bout against
<b>${safe(contract.opponent_name)}</b>
at the maximum weight of
<b>${safe(contract.maximum_weight || "")}</b>
pounds.
The event will be held on
<b>${safe(eventDate)}</b>
at
<b>${safe(contract.venue)}</b>
which is located
<b>${safe(contract.venue_address)}</b>.
Boxers will be paid after the final bout of the evening.
</p>

<div style="
  border:1px solid #111;
  padding:5px;
  margin:5px 0;
">
  <div style="
    font-weight:bold;
    text-align:center;
    margin-bottom:3px;
  ">
    TRAVEL / HOTEL / PER DIEM
  </div>

  <div>
    <b>Travel Type:</b>
    ${safe(contract.travel_type || "N/A")}
  </div>

  <div>
    <b>Travel Paid By:</b>
    ${safe(contract.travel_paid_by || "N/A")}
  </div>

  <div>
    <b>Travel Allowance / Reimbursement:</b>
    $${money(contract.travel_expense)}
  </div>

  <div>
    <b>${contract.ticket_allocation ? "Commission on other tickets" : "Ticket Sales Commission"}:</b>
    ${safe(contract.ticket_commission_percent || 0)}%
  </div>

  <div style="margin-top:3px;">
    <b>Hotel Provided:</b>
    ${safe(contract.hotel_provided || "No")}
  </div>

  <div>
    <b>Hotel:</b>
    ${safe(contract.hotel_name || "N/A")}
  </div>

  <div>
    <b>Hotel Nights:</b>
    ${safe(contract.hotel_nights || 0)}
  </div>

  <div style="margin-top:6px;">
    <b>Per Diem:</b>
    ${Number(contract.per_diem_days) > 0 ? "$" + money(contract.per_diem_daily) + " per day &times; " + safe(contract.per_diem_days) + " days =" : ""}
    <b>$${money(contract.per_diem_total)}</b>
  </div>
</div>

<section style="border:1px solid #111;padding:6px;margin:6px 0;overflow-wrap:anywhere;break-inside:avoid">
  <b>Additional Terms</b>
  <div style="margin-top:4px;white-space:pre-wrap">${safe(contract.additional_terms) || "______________________________"}</div>
</section>

<p>
Boxer hereby releases the Promoter, sponsors, and the State of Oklahoma,
or any agent, representative or employee thereof, from any and all claims
for liability, known or unknown at this time, arising from injuries,
mental and physical, which may be sustained by Boxer during participation
in this event.
</p>

<div class="initials">
  Boxer&rsquo;s Initials: __________________
</div>

<p>
<b>Failure to appear:</b>
If a boxer signs a contract and fails to appear at an event,
Boxer will be suspended for a period of 90 days unless he provides
documentation of extenuating circumstances and it is approved by
the Commission.
</p>

<p>
Boxer agrees not to participate in another event within 30 days
of this event unless approved by the promoter/matchmaker.
<b>Boxer&rsquo;s Initials:</b> __________________
</p>

<p>
In the event the opponent fails to appear or the event is canceled
due to no fault of the contestant named herein, promoter will pay
the contestant
<b>$${money(contract.cancellation_pay)}</b>.
</p>

<div class="signature-row">

  <div>
    Boxer&rsquo;s Signature:
    <span class="line"></span>
  </div>

  <div>
    GROSS PURSE:
    <b>$${money(contract.gross_purse)}</b>
  </div>

  <div>
    Boxer&rsquo;s Manager:
    <span class="line">
      ${safe(contract.boxer_manager)}
    </span>
  </div>

  <div>
    TRAVEL ALLOWANCE:
    <b>$${money(contract.travel_expense)}</b>
  </div>

  <div>
    Promoter/Matchmaker:
    <span class="line">
      ${safe(contract.promoter_matchmaker)}
    </span>
  </div>

  <div>
    ${deductions ? `<b>ITEMIZED PAYOUT DEDUCTIONS</b>${deductionRows}` : `Deductions: <b>$${money(contract.deductions)}</b>`}
  </div>

</div>

<p style="
  margin-top:7px;
  text-align:center;
  font-weight:bold;
">
  ${review ? 'PROJECTED NET PAYOUT:' : 'BOXER WILL BE PAID:'}
  $${money(deductions ? deductions.net_payout_cents/100 : contract.boxer_paid)}
</p>

</body>
</html>
`;
}


export function openOfficialContract(
  contract,
  autoPrint = false
) {
  const printWindow = window.open(
    "",
    "_blank",
    "width=900,height=1100"
  );

  if (!printWindow) {
    throw new Error(
      "Popup blocked. Please allow popups for TNGOS."
    );
  }

  const html =
    buildOfficialContractHtml(contract);

  printWindow.document.open();
  printWindow.document.write(html);
  printWindow.document.close();

  if (autoPrint) {
    printWindow.onload = () => {
      setTimeout(() => {
        printWindow.focus();
        printWindow.print();
      }, 250);
    };
  }
}
