# Immediate draft bouts and shared Outlook delivery

Creating a professional match offer (sent or saved draft) atomically creates a draft event bout and links offer.bout_id. Matching draft pairings are reused, including opposite-corner offers. An event row lock serializes card creation. Different opponents, non-draft bouts and conflicting weight/round/type terms return 409 without creating an offer. Existing ticket seller automation prepares both fighter links; creating an offer does not send email, sign a contract or confirm a fight.

Declining/withdrawing an offer leaves its draft bout in place. Staff can remove it through the existing bout Cancel/Remove action with a reason. Acceptance requires explicit contract generation and reuses the linked draft; removed/cancelled links cannot silently recreate a bout. Existing offers are not backfilled. Counteroffer term changes must be reconciled against the card before contract generation.

## Email routing

app.mail.delivery selects the administrator-connected Microsoft 365 mailbox for outbound fighter/member invitations, password resets, paid member activation, tickets and seller QR links, contract notices, marketing campaigns, revenue proposals/follow-ups and renewal reminders. Welcome letters, official messages, venue quotes and commission reports retain their existing Microsoft-aware path. Incoming Resend webhook ingestion is unchanged.

Microsoft messages use marketing@tngboxinggym.com with Sent Items enabled; inline QR content IDs, HTML/plain text, reply-to, CC and attachments are preserved. Caller idempotency keys remain stable. Enabled Microsoft delivery never falls back to Resend on a Graph error. Unknown submissions must be checked in Outlook Sent Items before manual resend. Acceptance is provider submission, not guaranteed inbox delivery. Historical failed emails are not replayed.

## Administrator connection required

TNGOS → System Overview → Microsoft 365 email. Save the organization's Microsoft Entra tenant/application IDs and client secret in the secure admin form. Register the exact callback URI shown there as a Web redirect. Grant delegated Mail.Send, User.Read and offline_access, then Save & connect and sign in as marketing@tngboxinggym.com. Shared mailboxes need separately authorized Send As configuration and are not supported by this personal-mailbox flow. Do not paste credentials into chat.

Until the mailbox is enabled, Resend remains selected and its quota applies. Exchange has its own mailbox, tenant and recipient limits; this change does not provision bulk-mail capacity. Live mailbox configuration could not be inspected because the production exec proxy was denied by network policy.
