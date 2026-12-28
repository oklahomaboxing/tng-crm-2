from .slot_quote import EmailQuote, email_quote, QuoteInput, SlotQuote, apply_new_contract_quote, quote_pdf, save_quote, workspace_quote
from .ticket_terms import contract_terms, compose_terms, editor_fields, read_terms
from app.mail.delivery import send_email, email_configured
import resend
from datetime import datetime
import os
import json
import urllib.request
import urllib.error
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
)
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Response, Request
from sqlalchemy.orm import Session
from sqlalchemy import or_, inspect, text, func
from ..database import get_db, engine
from ..models import User
from ..core.permissions import (
    require_admin,
    require_matchmaker_access,
    require_manager_access,
)
from .models import BoxingContract, BoxingSignedContractDocument, BoxingContractSignature, BoxingFighter, BoxingEvent, BoxingBout, BoxingEventChecklist, BoxingEventFee, BoxingSeries, BoxingSeriesFighter, BoxingSignedFighter, BoxingEventPublication, BoxingManagerAccount, BoxingManagerFighter, BoxingFighterAvailability, BoxingFightOffer, BoxingContractTemplateVersion
from .schemas import FighterCreate, EventCreate, BoutCreate, PublicFighterRegistration
from .service import fighter_dict, ranked_matches


def ensure_ticket_commission_schema():
    """
    Ensure existing PostgreSQL/SQLite installations have
    the per-fighter/per-bout ticket commission column.
    """
    table_name = BoxingContract.__tablename__

    inspector = inspect(engine)

    if table_name not in inspector.get_table_names():
        return

    existing = {
        column["name"]
        for column in inspector.get_columns(table_name)
    }

    if "ticket_commission_percent" in existing:
        return

    with engine.begin() as connection:
        connection.execute(
            text(
                f"ALTER TABLE {table_name} "
                "ADD COLUMN ticket_commission_percent FLOAT"
            )
        )


ensure_ticket_commission_schema()




def _docusign_config():
    integration_key = os.getenv(
        "DOCUSIGN_INTEGRATION_KEY",
        "",
    ).strip()

    user_id = os.getenv(
        "DOCUSIGN_USER_ID",
        "",
    ).strip()

    account_id = os.getenv(
        "DOCUSIGN_ACCOUNT_ID",
        "",
    ).strip()

    auth_server = os.getenv(
        "DOCUSIGN_AUTH_SERVER",
        "account-d.docusign.com",
    ).strip().replace(
        "https://",
        "",
    ).rstrip("/")

    base_uri = os.getenv(
        "DOCUSIGN_BASE_URI",
        "https://demo.docusign.net",
    ).strip().rstrip("/")

    private_key = os.getenv(
        "DOCUSIGN_PRIVATE_KEY",
        "",
    )

    if "\\n" in private_key:
        private_key = private_key.replace(
            "\\n",
            "\n",
        )

    missing = []

    if not integration_key:
        missing.append(
            "DOCUSIGN_INTEGRATION_KEY"
        )

    if not user_id:
        missing.append(
            "DOCUSIGN_USER_ID"
        )

    if not account_id:
        missing.append(
            "DOCUSIGN_ACCOUNT_ID"
        )

    if not private_key.strip():
        missing.append(
            "DOCUSIGN_PRIVATE_KEY"
        )

    if missing:
        print(
            "DOCUSIGN CONFIG ERROR: missing "
            + ", ".join(missing),
            flush=True,
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "DocuSign is not configured. Missing: "
                + ", ".join(missing)
            ),
        )

    return {
        "integration_key": integration_key,
        "user_id": user_id,
        "account_id": account_id,
        "auth_server": auth_server,
        "base_uri": base_uri,
        "private_key": private_key,
    }


def _docusign_access_token():
    import time
    import jwt
    import requests

    config = _docusign_config()

    now = int(time.time())

    from cryptography.hazmat.primitives import serialization

    try:
        private_key = serialization.load_pem_private_key(
            config["private_key"].encode("utf-8"),
            password=None,
        )
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
        if not isinstance(private_key, RSAPrivateKey):
            raise ValueError("An RSA private key is required")
    except Exception as exc:
        print(
            "DOCUSIGN PRIVATE KEY ERROR: "
            f"{exc.__class__.__name__}",
            flush=True,
        )
        raise HTTPException(
            status_code=503,
            detail=(
                "DocuSign private key could not be loaded: "
                f"{exc.__class__.__name__}"
            ),
        )

    assertion = jwt.encode(
        {
            "iss":
                config["integration_key"],
            "sub":
                config["user_id"],
            "aud":
                config["auth_server"],
            "iat":
                now,
            "exp":
                now + 3600,
            "scope":
                "signature impersonation",
        },
        private_key,
        algorithm="RS256",
    )

    try:
        response = requests.post(
            (
                "https://"
                f'{config["auth_server"]}'
                "/oauth/token"
            ),
            data={
                "grant_type":
                    "urn:ietf:params:oauth:"
                    "grant-type:jwt-bearer",
                "assertion": assertion,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
    except requests.RequestException:
        raise HTTPException(502, "DocuSign authentication service could not be reached. Check the connection before sending contracts.")

    if not response.ok:
        try:
            failure = response.json()
            error = str(failure.get("error") or "authentication_failed") if isinstance(failure, dict) else "authentication_failed"
            if isinstance(failure, dict) and failure.get("error_description") in {
                    "no_valid_keys_or_signatures", "consent_required", "user_not_found", "issuer_not_found"}:
                error = failure["error_description"]
        except ValueError:
            error = "authentication_failed"
        messages = {
            "no_valid_keys_or_signatures": "The RSA signing key does not match this DocuSign integration or environment. Register the server's public key under the configured integration in the matching demo or production account.",
            "consent_required": "The DocuSign sending user must grant signature and impersonation consent to this integration.",
            "user_not_found": "The configured DocuSign user was not found in this environment. Check the sending user ID and demo/production settings.",
            "issuer_not_found": "The integration key was not found in this DocuSign environment. Check the integration key and demo/production settings.",
            "invalid_grant": "DocuSign rejected the JWT grant. Check the integration, user, RSA key, consent, environment, and server clock.",
        }
        raise HTTPException(502, "DocuSign authentication failed: " + messages.get(error, "The provider rejected authentication. Check the sending account configuration."))

    try:
        body = response.json()
    except ValueError:
        raise HTTPException(502, "DocuSign returned an invalid authentication response.")

    if not isinstance(body, dict):
        raise HTTPException(502, "DocuSign returned an invalid authentication response.")
    access_token = str(
        body.get("access_token") or ""
    ).strip()

    if not access_token:
        raise HTTPException(
            status_code=502,
            detail=(
                "DocuSign did not return "
                "an access token."
            ),
        )

    return access_token


def _docusign_headers(token):
    return {
        "Authorization":
            f"Bearer {token}",
        "Accept":
            "application/json",
        "Content-Type":
            "application/json",
    }


def _docusign_api_base():
    config = _docusign_config()

    return (
        f'{config["base_uri"]}'
        "/restapi/v2.1/accounts/"
        f'{config["account_id"]}'
    )


def _docusign_error(
    response,
    fallback,
):
    try:
        body = response.json()

        message = (
            body.get("message")
            or body.get("errorCode")
            or body.get("error")
        )

        if message:
            return str(message)

    except Exception:
        pass

    value = str(
        getattr(
            response,
            "text",
            "",
        )
        or ""
    ).strip()

    if value:
        return value[:500]

    return fallback


def _adobe_sign_access_token():
    token = os.getenv(
        "ADOBE_SIGN_ACCESS_TOKEN",
        "",
    ).strip()

    if not token:
        raise HTTPException(
            status_code=503,
            detail=(
                "Adobe Sign is not configured. "
                "ADOBE_SIGN_ACCESS_TOKEN is missing."
            ),
        )

    return token


def _adobe_sign_headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }


def _adobe_sign_error(response, fallback):
    try:
        body = response.json()

        message = (
            body.get("message")
            or body.get("code")
            or body.get("error_description")
            or body.get("error")
        )

        if message:
            return str(message)

    except Exception:
        pass

    text_value = str(
        getattr(response, "text", "") or ""
    ).strip()

    if text_value:
        return text_value[:500]

    return fallback


def _adobe_sign_api_base(token):
    """
    Resolve the account-specific Acrobat Sign shard.

    ADOBE_SIGN_API_BASE_URL may optionally be supplied
    to avoid resolving /baseUris repeatedly.
    """

    configured = os.getenv(
        "ADOBE_SIGN_API_BASE_URL",
        "",
    ).strip()

    if configured:
        return configured.rstrip("/")

    import requests

    response = requests.get(
        (
            "https://api.adobesign.com"
            "/api/rest/v6/baseUris"
        ),
        headers=_adobe_sign_headers(token),
        timeout=10,
    )

    if not response.ok:
        raise HTTPException(
            status_code=502,
            detail=(
                "Adobe Sign base URI lookup failed: "
                + _adobe_sign_error(
                    response,
                    "Could not resolve Adobe Sign API base URI.",
                )
            ),
        )

    body = response.json()

    api_base = (
        body.get("apiAccessPoint")
        or body.get("api_access_point")
        or ""
    )

    api_base = str(api_base).strip().rstrip("/")

    if not api_base:
        raise HTTPException(
            status_code=502,
            detail=(
                "Adobe Sign did not return an "
                "apiAccessPoint."
            ),
        )

    return api_base


def _adobe_signing_url_from_response(
    payload,
    signer_email="",
):
    signer_email = str(
        signer_email or ""
    ).strip().lower()

    sets = (
        payload.get("signingUrlSetInfos")
        or payload.get("signing_url_set_infos")
        or []
    )

    fallback = ""

    for item in sets:
        urls = (
            item.get("signingUrls")
            or item.get("signing_urls")
            or []
        )

        for row in urls:
            url = (
                row.get("esignUrl")
                or row.get("esign_url")
                or ""
            )

            email = str(
                row.get("email") or ""
            ).strip().lower()

            if url and not fallback:
                fallback = url

            if (
                url
                and signer_email
                and email == signer_email
            ):
                return url

    return fallback



def _adobe_download_completed_pdf(
    api_base,
    token,
    agreement_id,
):
    import requests

    response = requests.get(
        (
            f"{api_base}/api/rest/v6/agreements/"
            f"{agreement_id}/combinedDocument"
        ),
        headers=_adobe_sign_headers(token),
        timeout=15,
    )

    if not response.ok:
        raise HTTPException(
            status_code=502,
            detail=(
                "Could not download completed Adobe contract: "
                + _adobe_sign_error(
                    response,
                    "Adobe completed document download failed.",
                )
            ),
        )

    contents = response.content

    if not contents or not contents.startswith(b"%PDF"):
        raise HTTPException(
            status_code=502,
            detail=(
                "Adobe did not return a valid signed PDF."
            ),
        )

    return contents


def _store_adobe_signed_pdf(
    db,
    contract,
    pdf_bytes,
):
    from datetime import datetime

    document = (
        db.query(BoxingSignedContractDocument)
        .filter(
            BoxingSignedContractDocument.contract_id
            == contract.id
        )
        .first()
    )

    if not document:
        document = BoxingSignedContractDocument(
            contract_id=contract.id,
        )
        db.add(document)

    document.file_name = (
        f"contract-{contract.id}-adobe-signed.pdf"
    )
    document.content_type = "application/pdf"
    document.file_size = len(pdf_bytes)
    document.file_data = pdf_bytes
    document.source = "adobe_sign"
    document.uploaded_by_user_id = None
    document.uploaded_by_name = (
        "Adobe Acrobat Sign"
    )
    document.uploaded_at = datetime.utcnow()

    contract.signature_provider = "adobe"
    contract.adobe_status = "SIGNED"
    contract.adobe_signed_at = (
        contract.adobe_signed_at
        or datetime.utcnow()
    )
    contract.adobe_last_synced_at = (
        datetime.utcnow()
    )

    # Keep the existing TNGOS contract workflow
    # compatible with signed contract logic.
    contract.status = "signed"

    return document


def _adobe_get_signing_url(
    api_base,
    token,
    agreement_id,
    signer_email="",
):
    import requests

    response = requests.get(
        (
            f"{api_base}/api/rest/v6/agreements/"
            f"{agreement_id}/signingUrls"
        ),
        headers=_adobe_sign_headers(token),
        timeout=10,
    )

    # Agreement creation is asynchronous.
    # Adobe can temporarily return 404 while processing.
    if response.status_code == 404:
        return ""

    if not response.ok:
        raise HTTPException(
            status_code=502,
            detail=(
                "Could not retrieve Adobe signing URL: "
                + _adobe_sign_error(
                    response,
                    "Adobe Sign signing URL request failed.",
                )
            ),
        )

    return _adobe_signing_url_from_response(
        response.json(),
        signer_email,
    )


def build_official_contract_pdf(
    contract,
    fighter,
    opponent,
    event,
    bout=None,
    deduction_summary=None,
):
    """
    Build the TNGOS Oklahoma boxing contract PDF with saved deduction details.

    This same PDF will be used for:
    - staff download
    - Acrobat Sign
    - completed contract storage
    - eventual commission submission
    """

    commission_label = (
        "Commission on other tickets" if read_terms(getattr(contract, "additional_terms", ""))[0]
        else "Ticket Sales Commission"
    )

    def value(obj, name, default=""):
        if obj is None:
            return default

        result = getattr(obj, name, default)

        if result is None:
            return default

        return result


    def text_value(obj, name, default=""):
        return str(
            value(obj, name, default)
        ).strip()


    def money(value):
        try:
            number = float(value or 0)
        except (TypeError, ValueError):
            number = 0

        if number.is_integer():
            return f"{int(number):,}"

        return f"{number:,.2f}"


    def fighter_address(row):
        direct = text_value(row, "address")

        if direct:
            return direct

        parts = [
            text_value(row, "city"),
            text_value(row, "state"),
            text_value(row, "country"),
        ]

        return ", ".join(
            part for part in parts if part
        )


    def safe(value):
        return xml_escape(
            str(value or "")
        )


    def contract_template_sections():
        import json

        defaults = {
            "bout_terms": (
                "Boxer agrees to participate in a {{rounds}} round bout "
                "against {{opponent_name}} at the maximum weight of "
                "{{maximum_weight}} pounds. The event will be held on "
                "{{event_date}} at {{venue}}, located at {{venue_address}}. "
                "Boxers will be paid after the final bout of the evening."
            ),
            "release": (
                "Boxer hereby releases the Promoter, sponsors, and the "
                "State of Oklahoma, or any agent, representative or employee "
                "thereof, from any and all claims for liability, known or "
                "unknown at this time, arising from injuries, mental and "
                "physical, which may be sustained by Boxer during "
                "participation in this event."
            ),
            "failure_to_appear": (
                "Failure to appear: If a boxer signs a contract and fails "
                "to appear at an event, Boxer will be suspended for a period "
                "of 90 days unless documentation of extenuating circumstances "
                "is provided and approved by the Commission."
            ),
            "other_event_restriction": (
                "Boxer agrees not to participate in another event within "
                "30 days of this event unless approved by the "
                "promoter/matchmaker."
            ),
            "cancellation": (
                "In the event the opponent fails to appear or the event is "
                "canceled due to no fault of the contestant named herein, "
                "promoter will pay the contestant ${{cancellation_pay}}."
            ),
        }

        raw = str(
            getattr(
                contract,
                "template_snapshot",
                "",
            )
            or ""
        ).strip()

        if not raw:
            return defaults

        try:
            stored = json.loads(raw)
        except Exception:
            return defaults

        if not isinstance(stored, dict):
            return defaults

        for key in list(defaults):
            if key in stored:
                defaults[key] = str(
                    stored.get(key) or ""
                )

        return defaults


    def render_contract_clause(
        template_text,
        mapping,
    ):
        result = str(template_text or "")

        for key, replacement in mapping.items():
            result = result.replace(
                "{{" + key + "}}",
                str(replacement or ""),
            )

        return safe(result)


    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.30 * inch,
        leftMargin=0.30 * inch,
        topMargin=0.28 * inch,
        bottomMargin=0.28 * inch,
        title=(
            f"{text_value(fighter, 'legal_name', 'Boxer')} "
            "Professional Boxing Contract"
        ),
        author="TNG Promotions",
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TNGContractTitle",
        parent=styles["Heading1"],
        fontName="Times-Bold",
        fontSize=12,
        leading=13,
        alignment=TA_CENTER,
        textColor=colors.black,
        spaceAfter=2,
    )

    subtitle_style = ParagraphStyle(
        "TNGContractSubtitle",
        parent=styles["Heading2"],
        fontName="Times-Bold",
        fontSize=11,
        leading=12,
        alignment=TA_CENTER,
        textColor=colors.black,
        spaceAfter=4,
    )

    body_style = ParagraphStyle(
        "TNGContractBody",
        parent=styles["BodyText"],
        fontName="Times-Roman",
        fontSize=8.3,
        leading=9.5,
        textColor=colors.black,
        spaceAfter=3,
    )

    small_style = ParagraphStyle(
        "TNGContractSmall",
        parent=body_style,
        fontSize=7.6,
        leading=8.6,
        textColor=colors.black,
    )

    center_bold = ParagraphStyle(
        "TNGCenterBold",
        parent=body_style,
        alignment=TA_CENTER,
        fontName="Times-Bold",
    )

    tag_style = ParagraphStyle(
        "AdobeTag",
        parent=body_style,
        fontSize=1,
        leading=1,
        textColor=colors.white,
        spaceAfter=0,
        spaceBefore=0,
    )

    story = []

    boxer_name = text_value(
        fighter,
        "legal_name",
        "Boxer",
    )

    opponent_name = text_value(
        opponent,
        "legal_name",
        "Opponent",
    )

    federal_id = (
        text_value(fighter, "federal_id")
        or text_value(fighter, "federal_id_number")
        or ""
    )

    manager_name = (
        text_value(fighter, "manager_name")
        or text_value(contract, "boxer_manager")
        or ""
    )

    event_date = (
        text_value(event, "event_date")
        or text_value(event, "date")
    )

    venue = text_value(event, "venue")

    venue_address = (
        text_value(event, "venue_address")
        or text_value(event, "address")
    )

    rounds = (
        text_value(bout, "rounds")
        or text_value(bout, "scheduled_rounds")
        or text_value(contract, "rounds")
    )

    template_sections = contract_template_sections()

    template_context = {
        "fighter_name": boxer_name,
        "opponent_name": opponent_name,
        "event_name":
            text_value(event, "name")
            or text_value(contract, "event_name"),
        "event_date": event_date,
        "venue": venue,
        "venue_address": venue_address,
        "rounds": rounds,
        "maximum_weight":
            value(contract, "maximum_weight"),
        "gross_purse":
            money(value(contract, "gross_purse")),
        "ticket_commission":
            value(
                contract,
                "ticket_commission_percent",
                0,
            ),
        "cancellation_pay":
            money(
                value(
                    contract,
                    "cancellation_pay",
                    0,
                )
            ),
        "promoter_name":
            value(contract, "promoter_name"),
        "promoter_matchmaker":
            value(
                contract,
                "promoter_matchmaker",
            ),
    }

    if deduction_summary and deduction_summary['signed_terms_locked']:
        story.append(Paragraph('<b>PAYOUT REVIEW COPY - RECORDED DEDUCTIONS</b>', center_bold))
        story.append(Paragraph('Deductions below are recorded payout adjustments. This review copy does not amend a sent or signed agreement and does not reproduce its signatures. Download the original signed contract separately. Ticket commissions are separate from this payout.', body_style))
        story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            "OKLAHOMA STATE ATHLETIC COMMISSION",
            title_style,
        )
    )

    story.append(
        Paragraph(
            "PROFESSIONAL BOXING CONTRACT REPORT",
            subtitle_style,
        )
    )

    story.append(
        Paragraph(
            (
                "Date the contract for this event is entered "
                f"into: <b>{safe(value(contract, 'contract_date'))}</b>"
            ),
            body_style,
        )
    )

    boxer_info = Paragraph(
        (
            "<b>Boxer's Information:</b><br/><br/>"
            f"Name: <b>{safe(boxer_name)}</b><br/>"
            f"Federal ID Number: <b>{safe(federal_id)}</b>"
            "<br/><br/>"
            f"Address: {safe(fighter_address(fighter))}"
            "<br/><br/>"
            f"Telephone: {safe(text_value(fighter, 'phone'))}"
        ),
        small_style,
    )

    promoter_info = Paragraph(
        (
            "<b>Promoter's Information:</b><br/><br/>"
            f"Name: {safe(value(contract, 'promoter_name'))}<br/>"
            f"Address: {safe(value(contract, 'promoter_address'))}"
            "<br/><br/>"
            f"Telephone: {safe(value(contract, 'promoter_phone'))}"
        ),
        small_style,
    )

    info_table = Table(
        [[boxer_info, promoter_info]],
        colWidths=[3.65 * inch, 3.65 * inch],
    )

    info_table.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
            ("INNERGRID", (0, 0), (-1, -1), 0.8, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )

    story.append(info_table)
    story.append(Spacer(1, 3))

    story.append(
        Paragraph(
            render_contract_clause(
                template_sections["bout_terms"],
                template_context,
            ),
            body_style,
        )
    )

    daily_breakdown = ""
    if value(contract, "per_diem_days", 0):
        daily_breakdown = (f"${money(value(contract, 'per_diem_daily'))} per day x "
                           f"{safe(value(contract, 'per_diem_days'))} days = ")
    travel_rows = [
        [
            Paragraph(
                "<b>TRAVEL / HOTEL / PER DIEM</b>",
                center_bold,
            )
        ],
        [
            Paragraph(
                (
                    "<b>Travel Type:</b> "
                    f"{safe(value(contract, 'travel_type', 'N/A'))}<br/>"
                    "<b>Travel Paid By:</b> "
                    f"{safe(value(contract, 'travel_paid_by', 'N/A'))}<br/>"
                    "<b>Travel Allowance / Reimbursement:</b> "
                    f"${money(value(contract, 'travel_expense'))}<br/>"
                    f"<b>{commission_label}:</b> "
                    f"{value(contract, 'ticket_commission_percent') or 0}%<br/>"
                    "<b>Hotel Provided:</b> "
                    f"{safe(value(contract, 'hotel_provided', 'No'))}<br/>"
                    "<b>Hotel:</b> "
                    f"{safe(value(contract, 'hotel_name', 'N/A'))}<br/>"
                    "<b>Hotel Nights:</b> "
                    f"{safe(value(contract, 'hotel_nights', 0))}<br/>"
                    "<b>Per Diem:</b> "
                    f"{daily_breakdown}"
                    f"<b>${money(value(contract, 'per_diem_total'))}</b>"
                ),
                small_style,
            )
        ],
    ]

    travel_table = Table(
        travel_rows,
        colWidths=[7.3 * inch],
    )

    travel_table.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ])
    )

    story.append(travel_table)
    story.append(Spacer(1, 3))

    terms = contract_terms(text_value(contract, "additional_terms"))
    terms_style = ParagraphStyle(
        "ContractAdditionalTerms", parent=body_style,
        borderWidth=0.6, borderColor=colors.black, borderPadding=5,
        leftIndent=12, rightIndent=12, spaceBefore=7, spaceAfter=9,
    )
    story.append(Paragraph(
        "<b>Additional Terms</b><br/>"
        + (safe(terms).replace("\n", "<br/>") if terms else "______________________________"),
        terms_style,
    ))

    story.append(
        Paragraph(
            render_contract_clause(
                template_sections["release"],
                template_context,
            ),
            body_style,
        )
    )

    # Hidden e-signature anchors are embedded directly on
    # the printed signing lines so DocuSign fields align
    # with the visible contract lines.
    initials_one = Table(
        [[Paragraph(
            (
                "<b>Boxer's Initials:</b> "
                '<font color="#FFFFFF" size="1">'
                "{{TNGInitials1_es_:signer1:initials}}"
                "</font>"
                "__________________"
            ),
            center_bold,
        )]],
        colWidths=[7.3 * inch],
    )

    initials_one.setStyle(
        TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.8, colors.black),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ])
    )

    story.append(initials_one)
    story.append(Spacer(1, 3))

    story.append(
        Paragraph(
            render_contract_clause(
                template_sections["failure_to_appear"],
                template_context,
            ),
            body_style,
        )
    )

    story.append(
        Paragraph(
            render_contract_clause(
                template_sections[
                    "other_event_restriction"
                ],
                template_context,
            ),
            body_style,
        )
    )

    story.append(
        Paragraph(
            (
                "<b>Boxer's Initials:</b> "
                '<font color="#FFFFFF" size="1">'
                "{{TNGInitials2_es_:signer1:initials}}"
                "</font>"
                "__________________"
            ),
            body_style,
        )
    )

    story.append(
        Paragraph(
            (
                "In the event the opponent fails to appear or the "
                "event is canceled due to no fault of the contestant "
                "named herein, promoter will pay the contestant "
                f"<b>${money(value(contract, 'cancellation_pay'))}</b>."
            ),
            body_style,
        )
    )

    signature_left = Paragraph(
        (
            "<b>Boxer's Signature:</b><br/><br/>"
            '<font color="#FFFFFF" size="1">'
            "{{TNGSignature_es_:signer1:signature}}"
            "</font>"
            "____________________________________<br/><br/>"
            "<b>Boxer's Manager:</b><br/>"
            f"{safe(manager_name)}"
            "<br/><br/>"
            "<b>Promoter/Matchmaker:</b><br/>"
            f"{safe(value(contract, 'promoter_matchmaker'))}"
        ),
        body_style,
    )

    financial_lines = (
        "<b>GROSS PURSE:</b> "
        f"${money(value(contract, 'gross_purse'))}<br/>"
        "<b>TRAVEL ALLOWANCE:</b> "
        f"${money(value(contract, 'travel_expense'))}<br/>"
    )
    if deduction_summary:
        if deduction_summary['per_diem_cents']:
            financial_lines += f"<b>PER DIEM:</b> ${deduction_summary['per_diem_cents']/100:,.2f}<br/>"
        story.append(Paragraph('<b>ITEMIZED PAYOUT DEDUCTIONS</b>', body_style))
        rows=[[Paragraph('<b>Description</b>', body_style), Paragraph('<b>Amount</b>', body_style)]]
        if deduction_summary['base_deductions_cents']:
            rows.append([Paragraph('Existing contract deductions', body_style), Paragraph(f"${deduction_summary['base_deductions_cents']/100:,.2f}", body_style)])
        for item in deduction_summary['items']:
            rows.append([Paragraph(safe(item['label']), body_style), Paragraph(f"${item['amount_cents']/100:,.2f}", body_style)])
        if len(rows)==1:rows.append([Paragraph('None', body_style),Paragraph('$0.00', body_style)])
        rows.append([Paragraph('<b>Total deductions</b>', body_style),Paragraph(f"<b>${deduction_summary['total_deductions_cents']/100:,.2f}</b>", body_style)])
        deduction_table=Table(rows,colWidths=[5.8*inch,1.5*inch],repeatRows=1)
        deduction_table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,-1),.3,colors.lightgrey),('BACKGROUND',(0,-1),(-1,-1),colors.HexColor('#f7e8ea'))]))
        story.extend([deduction_table,Spacer(1,8)])
        financial_lines += f"<b>TOTAL DEDUCTIONS:</b> ${deduction_summary['total_deductions_cents']/100:,.2f}"

    else:
        financial_lines += f"<b>Deductions:</b> ${money(value(contract, 'deductions'))}"
    money_right = Paragraph(financial_lines, body_style)

    signature_table = Table(
        [[signature_left, money_right]],
        colWidths=[4.4 * inch, 2.9 * inch],
    )

    signature_table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )

    story.append(
        KeepTogether([
            signature_table,
        ])
    )

    story.append(Spacer(1, 4))

    boxer_paid = deduction_summary['net_payout_cents']/100 if deduction_summary else value(contract, "boxer_paid")

    if boxer_paid in ("", None):
        try:
            boxer_paid = (
                float(value(contract, "gross_purse", 0))
                + float(value(contract, "travel_expense", 0))
                - float(value(contract, "deductions", 0))
            )
        except (TypeError, ValueError):
            boxer_paid = 0

    story.append(
        Paragraph(
            (
                ("<b>PROJECTED NET PAYOUT: " if deduction_summary and deduction_summary['signed_terms_locked'] else "<b>BOXER WILL BE PAID: ")
                + f"${money(boxer_paid)}</b>"
            ),
            center_bold,
        )
    )

    doc.build(story)

    pdf_bytes = buffer.getvalue()
    buffer.close()

    return pdf_bytes


def ensure_contract_travel_schema():
    """
    Add travel/lodging/per-diem columns to an existing
    boxing contract table.

    Works with PostgreSQL and SQLite.
    """
    table_name = BoxingContract.__tablename__
    inspector = inspect(engine)

    if table_name not in inspector.get_table_names():
        return

    existing = {
        column["name"]
        for column in inspector.get_columns(table_name)
    }

    required_columns = {
        "travel_type": "VARCHAR",
        "travel_paid_by": "VARCHAR",
        "hotel_provided": "VARCHAR",
        "hotel_name": "VARCHAR",
        "hotel_nights": "INTEGER",
        "per_diem_daily": "FLOAT",
        "per_diem_days": "INTEGER",
        "per_diem_total": "FLOAT",
        "signature_provider": "VARCHAR",
        "adobe_agreement_id": "VARCHAR",
        "adobe_status": "VARCHAR",
        "adobe_signing_url": "TEXT",
        "adobe_sent_at": "TIMESTAMP",
        "adobe_signed_at": "TIMESTAMP",
        "adobe_last_synced_at": "TIMESTAMP",
        "docusign_envelope_id": "VARCHAR",
        "docusign_status": "VARCHAR",
        "docusign_signing_url": "TEXT",
        "docusign_sent_at": "TIMESTAMP",
        "docusign_signed_at": "TIMESTAMP",
        "docusign_last_synced_at": "TIMESTAMP",
        "template_version": "VARCHAR",
        "template_snapshot": "TEXT",
    }

    missing = [
        (name, sql_type)
        for name, sql_type in required_columns.items()
        if name not in existing
    ]

    if not missing:
        return

    with engine.begin() as connection:
        for name, sql_type in missing:
            connection.execute(
                text(
                    f"ALTER TABLE {table_name} "
                    f"ADD COLUMN {name} {sql_type}"
                )
            )


ensure_contract_travel_schema()


PROMOTER_CHECKLIST = [
    (
        "promoter_license",
        "Promoter License Application, Payment & Surety Bond current."
    ),
    (
        "event_permit",
        "Event Permit to Commission and Payment."
    ),
    (
        "ticket_disclosure",
        "Disclosure of ticket prices, sponsorships, VIP tables, etc."
    ),
    (
        "insurance",
        "$10,000 Medical and $10,000 accidental death insurance submitted to Commission at least 24-48 hours prior to event."
    ),
    (
        "official_fees",
        "Official fees and other fees provided to Commission at weigh-in."
    ),
    (
        "ring_inspection",
        "Ring/cage set up for inspection a minimum of 2 hours prior to start."
    ),
    (
        "tickets_credentials",
        "Everyone entering venue has a ticket with price clearly marked or a Commission-issued credential."
    ),
    (
        "vip_sponsorship",
        "VIP and sponsorship table prices disclosed for assessment."
    ),
    (
        "canvas_cleaning",
        "Individuals assigned to wipe blood and clean canvas between rounds and bouts."
    ),
    (
        "safety_barrier",
        "Bicycle rack or other Commission-acceptable barrier between spectators and ringside."
    ),
    (
        "security",
        "Commission briefed on security measures; security posted at entrances, exits and dressing rooms."
    ),
    (
        "pregnancy_tests",
        "Pregnancy tests purchased and available for female fighters at pre-fight physicals."
    ),
    (
        "fighter_restrooms",
        "Restrooms accessible to fighters."
    ),
    (
        "dressing_room_water",
        "Water available in dressing rooms and at ringside."
    ),
    (
        "ringside_towels",
        "Towels available at ringside."
    ),
    (
        "ringside_tables",
        "Tables and chairs completely around ring for official use only; no ticketed seating inside safety barrier."
    ),
    (
        "corner_chairs",
        "Four chairs in each corner for Commission Inspector and three corners."
    ),
    (
        "judge_stools",
        "Three raised stools centered between corners for judges."
    ),
    (
        "ring_setup_brief",
        "Commission briefed on ring/cage setup and authorized apron personnel."
    ),
    (
        "commission_contact",
        "Individuals appointed to handle Commission concerns and available immediately."
    ),
    (
        "ambulance",
        "Ambulance with licensed transport/resuscitation medical personnel on site before and during event."
    ),
]


MATCHMAKER_CHECKLIST = [
    (
        "matchmaker_license",
        "Matchmaker License Application and Payment."
    ),
    (
        "bout_submission",
        "Bout information submitted to Commission at least 7-14 business days prior, including legal names, DOB, location, order, corner, sport, rounds and weight class."
    ),
    (
        "weigh_in_info",
        "Weigh-in time and location submitted to Commission."
    ),
    (
        "bout_contracts",
        "Bout contracts prepared for Commission at weigh-in."
    ),
    (
        "bloodwork",
        "All fighter bloodwork results turned into Commission prior to weigh-in."
    ),
    (
        "youth_release",
        "Special parent release form for youth kickboxers under 18 received by Commission 7-10 days before event when applicable."
    ),
    (
        "age_40_medicals",
        "Special medical exams for fighters age 40 and older received by Commission 7-10 days before event when applicable."
    ),
]


EVENT_FEES = [
    {
        "name": "Promoter License",
        "amount": "$250 + $10,000 Surety Bond",
    },
    {
        "name": "Matchmaker License",
        "amount": "$150",
    },
    {
        "name": "Event Permit",
        "amount": "$50 or $100 depending on event type",
    },
    {
        "name": "Sport Permits",
        "amount": "Permit required for each sport on card",
    },
    {
        "name": "Fighter Insurance",
        "amount": "Depends on carrier and number of bouts",
    },
    {
        "name": "Officials",
        "amount": "Promoter responsibility; varies by bouts, rounds, title fights and travel",
    },
    {
        "name": "Assessment",
        "amount": "5% gross ticket sales or $450 minimum",
    },
    {
        "name": "Vendor Assessment",
        "amount": "5% gross vendor sales",
    },
    {
        "name": "Streaming / Broadcast",
        "amount": "5% assessment",
    },
]


def seed_event_fees(db, event_id):
    existing = (
        db.query(BoxingEventFee)
        .filter(BoxingEventFee.event_id == event_id)
        .count()
    )

    if existing:
        return

    for index, fee in enumerate(EVENT_FEES):
        key = (
            fee["name"]
            .lower()
            .replace(" / ", "_")
            .replace(" ", "_")
            .replace("-", "_")
        )

        db.add(
            BoxingEventFee(
                event_id=event_id,
                fee_key=key,
                name=fee["name"],
                estimate=fee["amount"],
                paid=False,
            )
        )

    db.commit()


def seed_event_checklist(db, event_id):
    existing = (
        db.query(BoxingEventChecklist)
        .filter(BoxingEventChecklist.event_id == event_id)
        .count()
    )

    if existing:
        return

    order = 0

    for key, label in PROMOTER_CHECKLIST:
        db.add(
            BoxingEventChecklist(
                event_id=event_id,
                section="promoter",
                item_key=key,
                label=label,
                sort_order=order,
            )
        )
        order += 1

    order = 0

    for key, label in MATCHMAKER_CHECKLIST:
        db.add(
            BoxingEventChecklist(
                event_id=event_id,
                section="matchmaker",
                item_key=key,
                label=label,
                sort_order=order,
            )
        )
        order += 1

    db.commit()


def ensure_first_five_series(db):
    series = (
        db.query(BoxingSeries)
        .filter(BoxingSeries.slug == "first-5-fights")
        .first()
    )

    if series:
        return series

    series = BoxingSeries(
        name="First 5 Fights Series",
        slug="first-5-fights",
        description=(
            "TNG developmental series promoting fighters "
            "through their next five professional fights."
        ),
        target_fights=5,
        active=True,
    )

    db.add(series)
    db.commit()
    db.refresh(series)

    return series


def build_matchmaker_router(current_user_dependency):
    router = APIRouter(prefix="/api/boxing", tags=["boxing-matchmaker"])

    def require_staff(user):
        require_matchmaker_access(user)

    @router.post("/docusign/connection-check")
    def check_docusign_connection(user=Depends(current_user_dependency)):
        require_staff(user)
        import requests
        from urllib.parse import urlparse
        result = {"ready": False, "no_contracts_sent": True}
        try:
            config = _docusign_config()
            result["environment"] = "demo" if config["auth_server"] == "account-d.docusign.com" else "production"
            result["integration_key_suffix"] = config["integration_key"][-6:]
            token = _docusign_access_token()
            response = requests.get("https://" + config["auth_server"] + "/oauth/userinfo",
                headers={"Authorization": "Bearer " + token}, timeout=10)
            if not response.ok:
                raise HTTPException(502, "DocuSign authenticated, but the sending account could not be verified.")
            identity = response.json()
            if not isinstance(identity, dict) or not isinstance(identity.get("accounts"), list):
                raise ValueError("Invalid account response")
            accounts = identity["accounts"]
            account = next((a for a in accounts if isinstance(a, dict) and a.get("account_id") == config["account_id"]), None)
            if not account:
                raise HTTPException(502, "The configured sending user does not have access to the configured DocuSign account ID.")
            actual_base = str(account.get("base_uri") or "").rstrip("/")
            if actual_base != config["base_uri"]:
                result["account_api_host"] = urlparse(actual_base).hostname
                raise HTTPException(502, "DOCUSIGN_BASE_URI does not match this sending account. Update it to the account API host shown by this check.")
            result.update(ready=True, message="DocuSign authentication and account access verified. No contract was sent.")
        except HTTPException as exc:
            result["message"] = exc.detail
        except (requests.RequestException, ValueError, TypeError):
            result["message"] = "DocuSign connection could not be verified. Try again before sending a contract."
        return result

    @router.get("/docusign/public-key")
    def docusign_public_key(user=Depends(current_user_dependency)):
        require_admin(user)
        from cryptography.hazmat.primitives import serialization
        try:
            key = serialization.load_pem_private_key(_docusign_config()["private_key"].encode(), password=None)
            from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey
            if not isinstance(key, RSAPrivateKey):
                raise ValueError("RSA required")
            public_pem = key.public_key().public_bytes(serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo)
        except HTTPException:
            raise
        except (ValueError, TypeError):
            raise HTTPException(503, "The configured DocuSign RSA key could not be loaded.")
        return Response(public_pem, media_type="application/x-pem-file",
            headers={"Content-Disposition": 'attachment; filename="TNG-DocuSign-PUBLIC-key.pem"',
                     "Cache-Control": "no-store"})

    @router.post("/register-fighter")
    def public_register_fighter(
        data: PublicFighterRegistration,
        db: Session = Depends(get_db),
    ):
        legal_name = (data.legal_name or "").strip()

        if not legal_name:
            raise HTTPException(
                status_code=400,
                detail="Fighter name is required",
            )

        low = data.available_weight_min
        high = data.available_weight_max

        if low is not None and high is not None and low > high:
            low, high = high, low

        boxrec_id = (data.boxrec_id or "").strip()

        if boxrec_id:
            existing = (
                db.query(BoxingFighter)
                .filter(BoxingFighter.boxrec_id == boxrec_id)
                .first()
            )

            if existing:
                old_email = str(getattr(existing, "email", "") or "").strip()
                old_phone = str(getattr(existing, "phone", "") or "").strip()
                old_name = str(getattr(existing, "legal_name", "") or "").strip()

                reusable = not old_email and not old_phone

                if reusable:
                    existing.boxrec_id = ""
                    existing.boxrec_url = ""
                    db.commit()
                else:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"This BoxRec ID is already registered to "
                            f"{old_name or 'another fighter'}"
                        ),
                    )

        fight_weight = data.fight_weight

        if fight_weight is None and low is not None and high is not None:
            fight_weight = round((low + high) / 2, 1)

        row = BoxingFighter(
            legal_name=legal_name,
            boxrec_id=boxrec_id,
            boxrec_url=(
                f"https://boxrec.com/en/box-pro/{boxrec_id}"
                if boxrec_id
                else ""
            ),
            pro_record=(data.pro_record or "").strip(),
            stance=(data.stance or "").strip(),
            gym=(data.gym or "").strip(),

            city=(data.city or "").strip(),
            state=(data.state or "").strip(),
            country=(data.country or "").strip(),

            phone=(data.phone or "").strip(),
            email=(data.email or "").strip().lower(),

            instagram=(data.instagram or "").strip(),
            facebook=(data.facebook or "").strip(),
            tiktok=(data.tiktok or "").strip(),
            twitter=(data.twitter or "").strip(),

            submitted_by_name=(data.submitted_by_name or "").strip(),
            submitted_by_role=(data.submitted_by_role or "boxer").strip().lower(),
            submitted_by_phone=(data.submitted_by_phone or "").strip(),
            submitted_by_email=(data.submitted_by_email or "").strip().lower(),

            fight_weight=fight_weight,
            available_weight_min=low,
            available_weight_max=high,

            available=True,

            # Public registration does not automatically verify
            # commission/medical eligibility.
            suspension_status="needs_review",
            bloodwork_status="missing",
            ok_license_status="unknown",
            federal_id_status="unknown",

            source="fighter_registration",
        )

        db.add(row)
        db.commit()
        db.refresh(row)

        return {
            "success": True,
            "fighter": fighter_dict(row),
            "message": (
                f"{row.legal_name} was submitted to the TNG fighter pool."
            ),
        }


    @router.get("/contacts")
    def boxing_contacts(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighters = (
            db.query(BoxingFighter)
            .order_by(BoxingFighter.legal_name.asc())
            .all()
        )

        contacts = {}

        def add_contact(
            name,
            role,
            phone,
            email,
            fighter,
            instagram="",
            facebook="",
            tiktok="",
            twitter="",
        ):
            name = (name or "").strip()
            phone = (phone or "").strip()
            email = (email or "").strip().lower()

            if not name and not phone and not email:
                return

            key = (
                email
                or phone
                or f"{role}:{name.lower()}"
            )

            if key not in contacts:
                contacts[key] = {
                    "name": name,
                    "role": role,
                    "phone": phone,
                    "email": email,
                    "instagram": instagram or "",
                    "facebook": facebook or "",
                    "tiktok": tiktok or "",
                    "twitter": twitter or "",
                    "fighters": [],
                }

            contacts[key]["fighters"].append(
                {
                    "id": fighter.id,
                    "name": fighter.legal_name,
                    "record": fighter.pro_record or "",
                    "low_weight": fighter.available_weight_min,
                    "high_weight": fighter.available_weight_max,
                    "fight_weight": fighter.fight_weight,
                    "boxrec_id": fighter.boxrec_id or "",
                }
            )

        for fighter in fighters:
            add_contact(
                fighter.legal_name,
                "boxer",
                fighter.phone,
                fighter.email,
                fighter,
                fighter.instagram,
                fighter.facebook,
                fighter.tiktok,
                fighter.twitter,
            )

            add_contact(
                fighter.submitted_by_name,
                fighter.submitted_by_role or "contact",
                fighter.submitted_by_phone,
                fighter.submitted_by_email,
                fighter,
            )

            if fighter.manager_name:
                add_contact(
                    fighter.manager_name,
                    "manager",
                    fighter.manager_phone,
                    fighter.manager_email,
                    fighter,
                )

            if fighter.coach:
                add_contact(
                    fighter.coach,
                    "coach",
                    "",
                    "",
                    fighter,
                )

        return list(contacts.values())


    @router.get("/signed-fighters")
    def list_signed_fighters(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        rows = (
            db.query(BoxingSignedFighter)
            .order_by(
                BoxingSignedFighter.id.asc()
            )
            .all()
        )

        results = []

        for row in rows:
            fighter = (
                db.query(BoxingFighter)
                .filter(
                    BoxingFighter.id ==
                    row.fighter_id
                )
                .first()
            )

            if not fighter:
                continue

            results.append({
                "id": row.id,
                "fighter_id": row.fighter_id,

                "fighter":
                    fighter_dict(fighter),

                "signed_date":
                    row.signed_date,

                "start_date":
                    row.start_date,

                "end_date":
                    row.end_date,

                "agreement_type":
                    row.agreement_type,

                "status":
                    row.status,

                "exclusive":
                    bool(row.exclusive),

                "contract_on_file":
                    bool(row.contract_on_file),

                "notes":
                    row.notes,
            })

        return results


    @router.post("/signed-fighters")
    def sign_fighter(
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighter_id = data.get("fighter_id")

        try:
            fighter_id = int(fighter_id)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="fighter_id is required",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id ==
                fighter_id
            )
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        existing = (
            db.query(BoxingSignedFighter)
            .filter(
                BoxingSignedFighter.fighter_id ==
                fighter_id
            )
            .first()
        )

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Fighter is already signed",
            )

        row = BoxingSignedFighter(
            fighter_id=fighter_id,

            signed_date=str(
                data.get("signed_date") or ""
            ).strip(),

            start_date=str(
                data.get("start_date") or ""
            ).strip(),

            end_date=str(
                data.get("end_date") or ""
            ).strip(),

            agreement_type=str(
                data.get("agreement_type")
                or "development"
            ).strip(),

            status=str(
                data.get("status")
                or "active"
            ).strip(),

            exclusive=bool(
                data.get("exclusive", False)
            ),

            contract_on_file=bool(
                data.get(
                    "contract_on_file",
                    False
                )
            ),

            notes=str(
                data.get("notes") or ""
            ).strip(),
        )

        db.add(row)
        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "fighter_id": row.fighter_id,
            "fighter": fighter_dict(fighter),
            "signed_date": row.signed_date,
            "start_date": row.start_date,
            "end_date": row.end_date,
            "agreement_type": row.agreement_type,
            "status": row.status,
            "exclusive": bool(row.exclusive),
            "contract_on_file":
                bool(row.contract_on_file),
            "notes": row.notes,
        }


    @router.patch(
        "/signed-fighters/{signed_fighter_id}"
    )
    def update_signed_fighter(
        signed_fighter_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        row = (
            db.query(BoxingSignedFighter)
            .filter(
                BoxingSignedFighter.id ==
                signed_fighter_id
            )
            .first()
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Signed fighter not found",
            )

        for field in (
            "signed_date",
            "start_date",
            "end_date",
            "agreement_type",
            "status",
            "notes",
        ):
            if field in data:
                setattr(
                    row,
                    field,
                    str(
                        data.get(field) or ""
                    ).strip(),
                )

        if "exclusive" in data:
            row.exclusive = bool(
                data.get("exclusive")
            )

        if "contract_on_file" in data:
            row.contract_on_file = bool(
                data.get("contract_on_file")
            )

        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "fighter_id": row.fighter_id,
            "signed_date": row.signed_date,
            "start_date": row.start_date,
            "end_date": row.end_date,
            "agreement_type":
                row.agreement_type,
            "status": row.status,
            "exclusive":
                bool(row.exclusive),
            "contract_on_file":
                bool(row.contract_on_file),
            "notes": row.notes,
        }


    @router.delete(
        "/signed-fighters/{signed_fighter_id}"
    )
    def release_signed_fighter(
        signed_fighter_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        row = (
            db.query(BoxingSignedFighter)
            .filter(
                BoxingSignedFighter.id ==
                signed_fighter_id
            )
            .first()
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Signed fighter not found",
            )

        db.delete(row)
        db.commit()

        return {
            "ok": True,
            "id": signed_fighter_id,
        }


    @router.get("/series")
    def list_series(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        ensure_first_five_series(db)

        rows = (
            db.query(BoxingSeries)
            .order_by(BoxingSeries.id.asc())
            .all()
        )

        return [
            {
                "id": row.id,
                "name": row.name,
                "slug": row.slug,
                "description": row.description,
                "target_fights": row.target_fights,
                "active": bool(row.active),
            }
            for row in rows
        ]


    @router.get("/series/{series_id}/fighters")
    def list_series_fighters(
        series_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        rows = (
            db.query(BoxingSeriesFighter)
            .filter(
                BoxingSeriesFighter.series_id == series_id
            )
            .order_by(BoxingSeriesFighter.id.asc())
            .all()
        )

        results = []

        for row in rows:
            fighter = (
                db.query(BoxingFighter)
                .filter(
                    BoxingFighter.id == row.fighter_id
                )
                .first()
            )

            if not fighter:
                continue

            results.append({
                "id": row.id,
                "series_id": row.series_id,
                "fighter_id": row.fighter_id,

                "fighter": fighter_dict(fighter),

                "signed_date": row.signed_date,
                "start_record": row.start_record,

                "target_fights": row.target_fights,
                "fights_completed": row.fights_completed,

                "status": row.status,
                "notes": row.notes,

                "progress_label": (
                    f"{row.fights_completed} of "
                    f"{row.target_fights}"
                ),
            })

        return results


    @router.post("/series/{series_id}/fighters")
    def add_fighter_to_series(
        series_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        series = (
            db.query(BoxingSeries)
            .filter(BoxingSeries.id == series_id)
            .first()
        )

        if not series:
            raise HTTPException(
                status_code=404,
                detail="Series not found",
            )

        fighter_id = data.get("fighter_id")

        try:
            fighter_id = int(fighter_id)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="fighter_id is required",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        existing = (
            db.query(BoxingSeriesFighter)
            .filter(
                BoxingSeriesFighter.series_id == series_id,
                BoxingSeriesFighter.fighter_id == fighter_id,
            )
            .first()
        )

        if existing:
            raise HTTPException(
                status_code=409,
                detail="Fighter is already in this series",
            )

        signed_date = str(
            data.get("signed_date") or ""
        ).strip()

        start_record = str(
            data.get("start_record")
            or fighter.pro_record
            or ""
        ).strip()

        row = BoxingSeriesFighter(
            series_id=series_id,
            fighter_id=fighter_id,

            signed_date=signed_date,
            start_record=start_record,

            target_fights=int(
                data.get("target_fights")
                or series.target_fights
                or 5
            ),

            fights_completed=int(
                data.get("fights_completed") or 0
            ),

            status="active",

            notes=str(
                data.get("notes") or ""
            ).strip(),
        )

        db.add(row)
        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "series_id": row.series_id,
            "fighter_id": row.fighter_id,
            "fighter": fighter_dict(fighter),
            "signed_date": row.signed_date,
            "start_record": row.start_record,
            "target_fights": row.target_fights,
            "fights_completed": row.fights_completed,
            "status": row.status,
            "notes": row.notes,
            "progress_label": (
                f"{row.fights_completed} of "
                f"{row.target_fights}"
            ),
        }


    @router.patch("/series-fighters/{series_fighter_id}")
    def update_series_fighter(
        series_fighter_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        row = (
            db.query(BoxingSeriesFighter)
            .filter(
                BoxingSeriesFighter.id ==
                series_fighter_id
            )
            .first()
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Series fighter not found",
            )

        if "signed_date" in data:
            row.signed_date = str(
                data.get("signed_date") or ""
            ).strip()

        if "start_record" in data:
            row.start_record = str(
                data.get("start_record") or ""
            ).strip()

        if "notes" in data:
            row.notes = str(
                data.get("notes") or ""
            ).strip()

        if "fights_completed" in data:
            try:
                count = int(
                    data.get("fights_completed") or 0
                )
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid fight count",
                )

            count = max(
                0,
                min(count, row.target_fights or 5),
            )

            row.fights_completed = count

            if count >= (row.target_fights or 5):
                row.status = "graduated"

        if "status" in data:
            status = str(
                data.get("status") or ""
            ).strip().lower()

            allowed = {
                "active",
                "graduated",
                "released",
                "paused",
            }

            if status not in allowed:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid series status",
                )

            row.status = status

        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "fighter_id": row.fighter_id,
            "signed_date": row.signed_date,
            "start_record": row.start_record,
            "target_fights": row.target_fights,
            "fights_completed": row.fights_completed,
            "status": row.status,
            "notes": row.notes,
            "progress_label": (
                f"{row.fights_completed} of "
                f"{row.target_fights}"
            ),
        }



    @router.delete("/fighters/{fighter_id}")
    def delete_fighter_from_pool(
        fighter_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        fighter_name = fighter.legal_name

        # Archive instead of destroying historical records.
        fighter.available = False
        fighter.boxrec_id = ""
        fighter.boxrec_url = ""

        from ..fighter_portal.models import (
            FighterAccount,
            FighterInvite,
            FighterPhoto,
        )

        db.query(FighterPhoto).filter(
            FighterPhoto.fighter_id == fighter_id
        ).delete(synchronize_session=False)

        db.query(FighterInvite).filter(
            FighterInvite.fighter_id == fighter_id
        ).delete(synchronize_session=False)

        db.query(FighterAccount).filter(
            FighterAccount.fighter_id == fighter_id
        ).delete(synchronize_session=False)

        db.commit()

        return {
            "success": True,
            "fighter_id": fighter_id,
            "fighter_name": fighter_name,
            "archived": True,
            "message": (
                f"{fighter_name} removed from Fighter Pool."
            ),
        }


    @router.delete("/series-fighters/{series_fighter_id}")
    def remove_series_fighter(
        series_fighter_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        row = (
            db.query(BoxingSeriesFighter)
            .filter(
                BoxingSeriesFighter.id ==
                series_fighter_id
            )
            .first()
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Series fighter not found",
            )

        db.delete(row)
        db.commit()

        return {
            "ok": True,
            "id": series_fighter_id,
        }


    @router.get("/fighters")
    def list_fighters(db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        require_staff(user)
        return [
            fighter_dict(f)
            for f in (
                db.query(BoxingFighter)
                .filter(
                    or_(
                        BoxingFighter.available.is_(True),
                        BoxingFighter.available.is_(None),
                    )
                )
                .order_by(BoxingFighter.legal_name.asc())
                .all()
            )
        ]

    @router.get("/fighters/by-boxrec/{boxrec_id}")
    def get_fighter_by_boxrec(
        boxrec_id: str,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        normalized = str(boxrec_id or "").strip()

        if not normalized:
            raise HTTPException(status_code=400, detail="BoxRec ID is required")

        row = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.boxrec_id == normalized)
            .first()
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Fighter with this BoxRec ID is not in the TNG database yet",
            )

        return fighter_dict(row)

    @router.post("/fighters")
    def create_fighter(data: FighterCreate, db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        require_staff(user)

        payload = data.model_dump()
        boxrec_id = str(payload.get("boxrec_id") or "").strip()
        payload["boxrec_id"] = boxrec_id

        if boxrec_id:
            existing = (
                db.query(BoxingFighter)
                .filter(BoxingFighter.boxrec_id == boxrec_id)
                .first()
            )

            if existing:
                raise HTTPException(
                    status_code=409,
                    detail=f"BoxRec ID {boxrec_id} is already assigned to {existing.legal_name}",
                )

        row = BoxingFighter(**payload)
        db.add(row)
        db.commit()
        db.refresh(row)
        return fighter_dict(row)

    @router.patch("/fighters/{fighter_id}")
    def update_fighter(
        fighter_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        allowed = {
            "legal_name",
            "dob",
            "phone",
            "email",
            "city",
            "state",
            "country",
            "stance",
            "gym",
            "coach",

            "height_in",
            "reach_in",

            "walk_weight",
            "fight_weight",
            "available_weight_min",
            "available_weight_max",

            "pro_record",
            "amateur_record",

            "boxrec_id",
            "boxrec_url",

            "instagram",
            "facebook",
            "tiktok",
            "twitter",

            "manager_name",
            "manager_phone",
            "manager_email",

            "ok_license_status",
            "federal_id_status",
            "suspension_status",

            "bloodwork_status",
            "bloodwork_expires",

            "last_fight_date",
            "available",
        }

        if "boxrec_id" in data:
            boxrec_id = str(
                data.get("boxrec_id") or ""
            ).strip()

            if boxrec_id:
                duplicate = (
                    db.query(BoxingFighter)
                    .filter(
                        BoxingFighter.boxrec_id == boxrec_id,
                        BoxingFighter.id != fighter_id,
                    )
                    .first()
                )

                if duplicate:
                    raise HTTPException(
                        status_code=409,
                        detail=(
                            f"BoxRec ID {boxrec_id} is already "
                            f"assigned to {duplicate.legal_name}"
                        ),
                    )

        numeric_fields = {
            "height_in",
            "reach_in",
            "walk_weight",
            "fight_weight",
            "available_weight_min",
            "available_weight_max",
        }

        for key, value in data.items():
            if key not in allowed:
                continue

            if key in numeric_fields:
                if value in ("", None):
                    setattr(fighter, key, None)
                else:
                    try:
                        setattr(fighter, key, float(value))
                    except (TypeError, ValueError):
                        raise HTTPException(
                            status_code=400,
                            detail=f"Invalid value for {key}",
                        )

                continue

            if key == "available":
                setattr(
                    fighter,
                    key,
                    bool(value),
                )
                continue

            setattr(
                fighter,
                key,
                value if value is not None else "",
            )

        # Keep BoxRec URL synced with BoxRec ID.
        if fighter.boxrec_id:
            fighter.boxrec_url = (
                f"https://boxrec.com/en/box-pro/"
                f"{fighter.boxrec_id}"
            )

        db.commit()
        db.refresh(fighter)

        return fighter_dict(fighter)


    @router.patch("/fighters/{fighter_id}/bloodwork")
    def update_fighter_bloodwork(
        fighter_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        allowed_statuses = {
            "missing",
            "requested",
            "pending",
            "verified",
            "expired",
        }

        if "bloodwork_status" in data:
            status = str(
                data.get("bloodwork_status") or ""
            ).strip()

            if status not in allowed_statuses:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid bloodwork status",
                )

            fighter.bloodwork_status = status

        for field in (
            "bloodwork_provider",
            "bloodwork_requested_date",
            "bloodwork_completed_date",
            "bloodwork_expires",
            "bloodwork_notes",
        ):
            if field in data:
                setattr(
                    fighter,
                    field,
                    str(data.get(field) or "").strip(),
                )

        db.commit()
        db.refresh(fighter)

        return fighter_dict(fighter)


    @router.post("/fighters/{fighter_id}/find-socials")
    def find_fighter_socials(
        fighter_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        api_key = os.getenv("OPENAI_API_KEY")

        if not email_configured():
            raise HTTPException(
                status_code=503,
                detail="OPENAI_API_KEY is not configured.",
            )

        context = f"""
Fighter name: {fighter.legal_name}
BoxRec ID: {getattr(fighter, "boxrec_id", "") or ""}
BoxRec URL: {getattr(fighter, "boxrec_url", "") or ""}
Pro record: {fighter.pro_record or ""}
Gym: {fighter.gym or ""}
Coach: {fighter.coach or ""}
City: {fighter.city or ""}
State: {fighter.state or ""}
Country: {fighter.country or ""}
"""

        prompt = f"""
Search the public web for the most likely official
or authentic social media profiles for this
professional boxer.

{context}

Search specifically for:

Instagram
Facebook
TikTok
X / Twitter

Use boxing identity clues including:
- exact fighter name
- BoxRec identity
- city/state/country
- boxing gym
- coach
- boxing-related profile descriptions
- fight photos/posts
- matching professional boxing information

DO NOT guess.

If there is not enough evidence, omit the result.

Return ONLY valid JSON in exactly this shape:

{{
  "candidates": [
    {{
      "platform": "instagram",
      "url": "https://...",
      "handle": "@example",
      "confidence": 92,
      "reason": "Name, boxing gym and location match"
    }}
  ]
}}

Rules:
- confidence must be 0 through 100
- only public profile URLs
- do not return fan pages unless clearly labeled
- do not invent URLs
- maximum 3 candidates per platform
"""

        payload = {
            "model": "gpt-5.6",
            "tools": [
                {
                    "type": "web_search"
                }
            ],
            "tool_choice": "required",
            "input": prompt,
        }

        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=120,
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(
                    exc.read().decode("utf-8")
                )

                detail = (
                    body.get("error", {})
                    .get("message")
                    or "Social search failed."
                )

            except Exception:
                detail = "Social search failed."

            raise HTTPException(
                status_code=502,
                detail=detail,
            )

        output_text = ""

        for item in result.get("output", []):
            if item.get("type") != "message":
                continue

            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    output_text += content.get("text", "")

        cleaned = output_text.strip()

        if cleaned.startswith("```"):
            cleaned = cleaned.replace("```json", "")
            cleaned = cleaned.replace("```", "")
            cleaned = cleaned.strip()

        try:
            data = json.loads(cleaned)
        except Exception:
            raise HTTPException(
                status_code=502,
                detail="AI returned an invalid social-search response.",
            )

        allowed_domains = {
            "instagram": (
                "instagram.com",
            ),
            "facebook": (
                "facebook.com",
                "fb.com",
            ),
            "tiktok": (
                "tiktok.com",
            ),
            "twitter": (
                "x.com",
                "twitter.com",
            ),
        }

        clean_candidates = []

        for candidate in data.get("candidates", []):

            platform = str(
                candidate.get("platform") or ""
            ).strip().lower()

            if platform == "x":
                platform = "twitter"

            if platform not in allowed_domains:
                continue

            url = str(
                candidate.get("url") or ""
            ).strip()

            if not url.startswith(("http://", "https://")):
                continue

            if not any(
                domain in url.lower()
                for domain in allowed_domains[platform]
            ):
                continue

            try:
                confidence = int(
                    candidate.get("confidence") or 0
                )
            except Exception:
                confidence = 0

            confidence = max(
                0,
                min(100, confidence),
            )

            clean_candidates.append({
                "platform": platform,
                "url": url,
                "handle": str(
                    candidate.get("handle") or ""
                ).strip(),
                "confidence": confidence,
                "reason": str(
                    candidate.get("reason") or ""
                ).strip(),
            })

        clean_candidates.sort(
            key=lambda x: -x["confidence"]
        )

        return {
            "fighter": fighter_dict(fighter),
            "candidates": clean_candidates,
        }


    @router.patch("/fighters/{fighter_id}/socials")
    def save_fighter_social(
        fighter_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        allowed = {
            "instagram",
            "facebook",
            "tiktok",
            "twitter",
        }

        for key, value in data.items():
            if key not in allowed:
                continue

            setattr(
                fighter,
                key,
                str(value or "").strip(),
            )

        db.commit()
        db.refresh(fighter)

        return fighter_dict(fighter)


    @router.get("/calendar")
    def get_fight_calendar(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        events = (
            db.query(BoxingEvent)
            .order_by(
                BoxingEvent.event_date.asc(),
                BoxingEvent.id.asc(),
            )
            .all()
        )

        publication_rows = (
            db.query(BoxingEventPublication)
            .all()
        )

        publication_by_event = {
            row.event_id: row
            for row in publication_rows
        }

        results = []

        for event in events:
            publication = publication_by_event.get(
                event.id
            )

            results.append({
                "id": event.id,
                "slug": event.slug,
                "name": event.name,
                "venue": event.venue,
                "venue_address": event.venue_address,
                "event_date": event.event_date,
                "status": event.status,

                "published": (
                    bool(publication.published)
                    if publication
                    else False
                ),

                "public_title": (
                    publication.public_title
                    if publication
                    else ""
                ),

                "doors_time": (
                    publication.doors_time
                    if publication
                    else ""
                ),

                "first_bout_time": (
                    publication.first_bout_time
                    if publication
                    else ""
                ),

                "ticket_url": (
                    publication.ticket_url
                    if publication
                    else ""
                ),

                "poster_url": (
                    publication.poster_url
                    if publication
                    else ""
                ),

                "public_notes": (
                    publication.public_notes
                    if publication
                    else ""
                ),
            })

        return results


    @router.patch("/calendar/{event_id}")
    def update_calendar_publication(
        event_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == event_id)
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        row = (
            db.query(BoxingEventPublication)
            .filter(
                BoxingEventPublication.event_id ==
                event_id
            )
            .first()
        )

        if not row:
            row = BoxingEventPublication(
                event_id=event_id
            )

            db.add(row)

        if "published" in data:
            row.published = bool(
                data.get("published")
            )

        for field in (
            "public_title",
            "doors_time",
            "first_bout_time",
            "ticket_url",
            "poster_url",
            "public_notes",
        ):
            if field in data:
                setattr(
                    row,
                    field,
                    str(
                        data.get(field) or ""
                    ).strip(),
                )

        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "event_id": row.event_id,
            "published": bool(row.published),
            "public_title": row.public_title,
            "doors_time": row.doors_time,
            "first_bout_time": row.first_bout_time,
            "ticket_url": row.ticket_url,
            "poster_url": row.poster_url,
            "public_notes": row.public_notes,
        }


    @router.get("/public/fight-calendar")
    def public_fight_calendar(
        db: Session = Depends(get_db),
    ):
        rows = (
            db.query(
                BoxingEvent,
                BoxingEventPublication,
            )
            .join(
                BoxingEventPublication,
                BoxingEventPublication.event_id ==
                BoxingEvent.id,
            )
            .filter(
                BoxingEventPublication.published ==
                True
            )
            .order_by(
                BoxingEvent.event_date.asc(),
                BoxingEvent.id.asc(),
            )
            .all()
        )

        return [
            {
                "id": event.id,
                "slug": event.slug,

                "name": (
                    publication.public_title
                    or event.name
                ),

                "venue": event.venue,
                "venue_address":
                    event.venue_address,

                "event_date":
                    event.event_date,

                "doors_time":
                    publication.doors_time,

                "first_bout_time":
                    publication.first_bout_time,

                "ticket_url":
                    publication.ticket_url,

                "poster_url":
                    publication.poster_url,

                "public_notes":
                    publication.public_notes,
            }
            for event, publication in rows
        ]


    @router.get("/events")
    def list_events(db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        require_staff(user)
        rows = db.query(BoxingEvent).order_by(BoxingEvent.event_date.desc()).all()
        return [
            {
                "id": e.id,
                "slug": e.slug,
                "name": e.name,
                "venue": e.venue,
                "venue_address": e.venue_address,
                "event_date": e.event_date,
                "status": e.status,
            }
            for e in rows
        ]

    @router.put("/bouts/{bout_id}/slot-quote")
    def put_slot_quote(bout_id: int, data: QuoteInput, db: Session = Depends(get_db),
                       user=Depends(current_user_dependency)):
        require_staff(user)
        return save_quote(db, bout_id, data)

    @router.post("/bouts/{bout_id}/slot-quote/email")
    def send_manager_quote(bout_id: int, data: EmailQuote, db: Session = Depends(get_db),
                           user=Depends(current_user_dependency)):
        require_staff(user)
        return email_quote(db, bout_id, data)

    @router.get("/bouts/{bout_id}/slot-quote.pdf")
    def get_slot_pdf(bout_id: int, version: int, db: Session = Depends(get_db),
                     user=Depends(current_user_dependency)):
        from fastapi import Response
        require_staff(user)
        return Response(quote_pdf(db, bout_id, version), media_type="application/pdf",
                        headers={"Cache-Control": "private, no-store"})

    @router.get("/events/{event_id}/workspace")
    def get_event_workspace(
        event_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == event_id)
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        seed_event_checklist(db, event_id)
        seed_event_fees(db, event_id)

        bouts = (
            db.query(BoxingBout)
            .filter(BoxingBout.event_id == event_id)
            .order_by(BoxingBout.bout_order.asc(), BoxingBout.id.asc())
            .all()
        )

        fighter_ids = set()
        active_bout_count = 0
        cancelled_bout_count = 0

        for bout in bouts:
            bout_status = (bout.status or "draft").lower()
            is_active_bout = bout_status not in ("cancelled", "void")

            if is_active_bout:
                active_bout_count += 1

                if bout.red_fighter_id:
                    fighter_ids.add(bout.red_fighter_id)

                if bout.blue_fighter_id:
                    fighter_ids.add(bout.blue_fighter_id)
            else:
                cancelled_bout_count += 1


        first_five_series = (
            db.query(BoxingSeries)
            .filter(
                BoxingSeries.slug == "first-5-fights"
            )
            .first()
        )

        series_by_fighter = {}

        if first_five_series and fighter_ids:
            series_rows = (
                db.query(BoxingSeriesFighter)
                .filter(
                    BoxingSeriesFighter.series_id ==
                    first_five_series.id,

                    BoxingSeriesFighter.fighter_id.in_(
                        fighter_ids
                    ),
                )
                .all()
            )

            series_by_fighter = {
                row.fighter_id: row
                for row in series_rows
            }


        def event_series_payload(fighter_id):
            row = series_by_fighter.get(fighter_id)

            if not row:
                return None

            completed = int(
                row.fights_completed or 0
            )

            target = int(
                row.target_fights or 5
            )

            if completed >= target:
                next_fight_number = target
            else:
                next_fight_number = completed + 1

            return {
                "id": row.id,
                "series_id": row.series_id,
                "name": (
                    first_five_series.name
                    if first_five_series
                    else "First 5 Fights Series"
                ),
                "slug": "first-5-fights",
                "signed_date": row.signed_date,
                "start_record": row.start_record,
                "fights_completed": completed,
                "target_fights": target,
                "next_fight_number": next_fight_number,
                "status": row.status,
                "notes": row.notes,
            }


        quotes = {q.bout_id: q for q in db.query(SlotQuote).filter(
            SlotQuote.bout_id.in_([b.id for b in bouts])
        ).all()}
        bout_rows = []

        for bout in bouts:
            bout_status = (bout.status or "draft").lower()
            is_active_bout = bout_status not in ("cancelled", "void")

            red_contract = (
                db.query(BoxingContract)
                .filter(
                    BoxingContract.bout_id == bout.id,
                    BoxingContract.fighter_id ==
                    bout.red_fighter_id,
                )
                .order_by(BoxingContract.id.desc())
                .first()
            )

            blue_contract = (
                db.query(BoxingContract)
                .filter(
                    BoxingContract.bout_id == bout.id,
                    BoxingContract.fighter_id ==
                    bout.blue_fighter_id,
                )
                .order_by(BoxingContract.id.desc())
                .first()
            )

            def contract_summary(contract):
                if not contract:
                    return None

                change_request = ""

                terms = str(
                    contract.additional_terms or ""
                )

                marker = "[FIGHTER CHANGE REQUEST]"

                if marker in terms:
                    change_request = (
                        terms.split(marker)[-1].strip()
                    )

                signature = (
                    db.query(BoxingContractSignature)
                    .filter(
                        BoxingContractSignature.contract_id
                        == contract.id
                    )
                    .first()
                )

                return {
                    "id": contract.id,
                    "fighter_id": contract.fighter_id,
                    "status": contract.status or "draft",

                    "signature_provider":
                        contract.signature_provider or "tng",

                    "adobe_agreement_id":
                        contract.adobe_agreement_id or "",

                    "adobe_status":
                        contract.adobe_status or "",

                    "adobe_sent_at":
                        contract.adobe_sent_at,

                    "adobe_signed_at":
                        contract.adobe_signed_at,

                    "docusign_envelope_id":
                        getattr(
                            contract,
                            "docusign_envelope_id",
                            "",
                        ) or "",

                    "docusign_status":
                        getattr(
                            contract,
                            "docusign_status",
                            "",
                        ) or "",

                    "docusign_sent_at":
                        getattr(
                            contract,
                            "docusign_sent_at",
                            None,
                        ),

                    "docusign_signed_at":
                        getattr(
                            contract,
                            "docusign_signed_at",
                            None,
                        ),

                    "electronic_signature": (
                        {
                            "signed": True,
                            "typed_legal_name":
                                signature.typed_legal_name,
                            "signed_at":
                                signature.signed_at,
                            "snapshot_sha256":
                                signature.snapshot_sha256,
                            "template_version":
                                signature.template_version,
                            "signer_user_id":
                                signature.signer_user_id,
                        }
                        if signature
                        else None
                    ),
                    "contract_date":
                        contract.contract_date or "",
                    "maximum_weight":
                        contract.maximum_weight,
                    "gross_purse":
                        contract.gross_purse or 0,
                    "ticket_commission_percent":
                        getattr(
                            contract,
                            "ticket_commission_percent",
                            0,
                        )
                        or 0,
                    "travel_expense":
                        contract.travel_expense or 0,
                    "per_diem_total": contract.per_diem_total or 0,
                    **editor_fields(contract),
                    **{key: getattr(contract, key, None) for key in (
                        "travel_type", "travel_paid_by", "hotel_provided", "hotel_name",
                        "hotel_nights", "per_diem_daily", "per_diem_days",
                    )},
                    "change_request":
                        change_request,
                }

            bout_rows.append({
                "slot_quote": workspace_quote(quotes.get(bout.id), bout),
                "red_fighter_id": bout.red_fighter_id,
                "blue_fighter_id": bout.blue_fighter_id,
                "id": bout.id,
                "bout_order": bout.bout_order or 0,
                "status": bout.status,
                "is_active": is_active_bout,
                "weight_agreed": bout.weight_agreed,
                "rounds": bout.rounds,
                "bout_type": bout.bout_type,
                "red_purse": bout.red_purse,
                "blue_purse": bout.blue_purse,
                "match_score": bout.match_score,
                "notes": bout.notes,

                "red": fighter_dict(
                    bout.red_fighter
                ),

                "blue": fighter_dict(
                    bout.blue_fighter
                ),

                "red_series":
                    event_series_payload(
                        bout.red_fighter_id
                    ),

                "blue_series":
                    event_series_payload(
                        bout.blue_fighter_id
                    ),

                "red_contract":
                    contract_summary(red_contract),

                "blue_contract":
                    contract_summary(blue_contract),
            })


        fighters = []

        if fighter_ids:
            fighter_rows = (
                db.query(BoxingFighter)
                .filter(
                    BoxingFighter.id.in_(
                        fighter_ids
                    )
                )
                .all()
            )

            fighters = [
                fighter_dict(f)
                for f in fighter_rows
            ]


        checklist = (
            db.query(BoxingEventChecklist)
            .filter(BoxingEventChecklist.event_id == event_id)
            .order_by(
                BoxingEventChecklist.section.asc(),
                BoxingEventChecklist.sort_order.asc(),
            )
            .all()
        )

        checklist_rows = [
            {
                "id": row.id,
                "section": row.section,
                "item_key": row.item_key,
                "label": row.label,
                "status": row.status,
                "due_date": row.due_date,
                "assigned_to": row.assigned_to,
                "notes": row.notes,
            }
            for row in checklist
        ]

        return {
            "event": {
                "id": event.id,
                "slug": event.slug,
                "name": event.name,
                "venue": event.venue,
                "venue_address": event.venue_address,
                "event_date": event.event_date,
                "status": event.status,
            },
            "bouts": bout_rows,
            "active_bout_count": active_bout_count,
            "cancelled_bout_count": cancelled_bout_count,
            "fighters": fighters,
            "checklist": checklist_rows,
            "fees": [
                {
                    "id": fee.id,
                    "fee_key": fee.fee_key,
                    "name": fee.name,
                    "estimate": fee.estimate,
                    "actual_amount": fee.actual_amount,
                    "paid": bool(fee.paid),
                    "due_date": fee.due_date,
                    "payee": fee.payee,
                    "notes": fee.notes,
                }
                for fee in (
                    db.query(BoxingEventFee)
                    .filter(BoxingEventFee.event_id == event_id)
                    .order_by(BoxingEventFee.id.asc())
                    .all()
                )
            ],
        }


    @router.patch("/events/{event_id}/venue")
    def update_event_venue(
        event_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == event_id)
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        venue = str(data.get("venue") or "").strip()
        venue_address = str(
            data.get("venue_address") or ""
        ).strip()

        event.venue = venue
        event.venue_address = venue_address

        contracts = (
            db.query(BoxingContract)
            .filter(BoxingContract.event_id == event_id)
            .all()
        )

        updated_contracts = 0
        preserved_signed_contracts = 0

        for contract in contracts:
            electronic_signature = (
                db.query(BoxingContractSignature)
                .filter(
                    BoxingContractSignature.contract_id
                    == contract.id
                )
                .first()
            )

            if electronic_signature:
                preserved_signed_contracts += 1
                continue

            contract.venue = venue
            contract.venue_address = venue_address
            updated_contracts += 1

        db.commit()
        db.refresh(event)

        return {
            "message": "Venue updated",
            "event": {
                "id": event.id,
                "venue": event.venue,
                "venue_address": event.venue_address,
            },
            "contracts_updated": updated_contracts,
            "signed_contracts_preserved":
                preserved_signed_contracts,
        }

    @router.patch("/events/{event_id}/fees/{fee_id}")
    def update_event_fee(
        event_id: int,
        fee_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        fee = (
            db.query(BoxingEventFee)
            .filter(
                BoxingEventFee.id == fee_id,
                BoxingEventFee.event_id == event_id,
            )
            .first()
        )

        if not fee:
            raise HTTPException(
                status_code=404,
                detail="Fee not found",
            )

        if "actual_amount" in data:
            value = data.get("actual_amount")

            if value in ("", None):
                fee.actual_amount = None
            else:
                try:
                    fee.actual_amount = float(value)
                except (TypeError, ValueError):
                    raise HTTPException(
                        status_code=400,
                        detail="Invalid actual amount",
                    )

        if "paid" in data:
            fee.paid = bool(data.get("paid"))

        for field in (
            "due_date",
            "payee",
            "notes",
        ):
            if field in data:
                setattr(
                    fee,
                    field,
                    str(data.get(field) or "").strip(),
                )

        db.commit()
        db.refresh(fee)

        return {
            "id": fee.id,
            "actual_amount": fee.actual_amount,
            "paid": bool(fee.paid),
            "due_date": fee.due_date,
            "payee": fee.payee,
            "notes": fee.notes,
        }


    @router.post("/events/{event_id}/generate-promo")
    def generate_event_promo(
        event_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        api_key = os.getenv("OPENAI_API_KEY")

        if not email_configured():
            raise HTTPException(
                status_code=503,
                detail="OPENAI_API_KEY is not configured on the server.",
            )

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == event_id)
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        bouts = (
            db.query(BoxingBout)
            .filter(BoxingBout.event_id == event_id)
            .order_by(
                BoxingBout.bout_order.asc(),
                BoxingBout.id.asc(),
            )
            .all()
        )

        bout_lines = []

        for index, bout in enumerate(bouts, start=1):

            red = (
                db.query(BoxingFighter)
                .filter(
                    BoxingFighter.id ==
                    bout.red_fighter_id
                )
                .first()
            )

            blue = (
                db.query(BoxingFighter)
                .filter(
                    BoxingFighter.id ==
                    bout.blue_fighter_id
                )
                .first()
            )

            red_name = (
                red.legal_name
                if red
                else "TBA"
            )

            blue_name = (
                blue.legal_name
                if blue
                else "TBA"
            )

            order = bout.bout_order or index

            weight = (
                f"{bout.weight_agreed:g} LB"
                if bout.weight_agreed
                else "WEIGHT TBA"
            )

            rounds = (
                f"{bout.rounds} ROUNDS"
                if bout.rounds
                else ""
            )

            bout_lines.append(
                f"BOUT {order}: "
                f"{red_name} VS {blue_name} — "
                f"{weight} {rounds}".strip()
            )

        card = "\n".join(bout_lines)

        if not card:
            card = "FIGHT CARD TO BE ANNOUNCED"

        event_name = (
            event.name or "TNG BOXING"
        )

        event_date = (
            str(event.event_date)
            if event.event_date
            else "DATE TBA"
        )

        venue = (
            event.venue or "VENUE TBA"
        )

        location = (
            event.venue_address or ""
        )

        prompt = f"""
Create a premium vertical professional boxing
event promotional poster.

BRAND:
TNG Boxing / The Next Generation

EVENT:
{event_name}

DATE:
{event_date}

VENUE:
{venue}

LOCATION:
{location}

OFFICIAL FIGHT CARD IN EXACT BOUT ORDER:
{card}

DESIGN DIRECTION:
High-end professional boxing promotion.
Dramatic arena lighting.
Black, deep red, white, metallic accents.
Premium championship fight-night atmosphere.
Strong visual hierarchy.
Modern combat sports advertising.
Powerful but clean.
Suitable for Facebook, Instagram and print.

Keep the event title highly visible.

Represent the fighters as dramatic boxing
figures, silhouettes, gloves, ring lighting,
smoke, ropes, arena lights or premium
fight-poster imagery.

IMPORTANT:
Use the fighter names and bout information
provided above.
Do not invent additional fighters.
Do not invent additional bouts.
Do not change the bout order.
Do not add fake sponsors.
Do not add fake ticket information.
"""

        payload = {
            "model": "gpt-image-2",
            "prompt": prompt,
            "n": 1,
            "size": "1024x1536",
            "quality": "medium",
            "output_format": "png",
        }

        request = urllib.request.Request(
            "https://api.openai.com/v1/images/generations",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=180,
            ) as response:
                result = json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as exc:
            try:
                error_body = json.loads(
                    exc.read().decode("utf-8")
                )

                detail = (
                    error_body
                    .get("error", {})
                    .get("message")
                    or "OpenAI image generation failed."
                )

            except Exception:
                detail = "OpenAI image generation failed."

            raise HTTPException(
                status_code=502,
                detail=detail,
            )

        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Promo generation failed: {exc}",
            )

        images = result.get("data") or []

        if not images:
            raise HTTPException(
                status_code=502,
                detail="OpenAI did not return an image.",
            )

        image_base64 = (
            images[0].get("b64_json") or ""
        )

        if not image_base64:
            raise HTTPException(
                status_code=502,
                detail="Generated image data was missing.",
            )

        return {
            "image": (
                "data:image/png;base64,"
                + image_base64
            ),
            "event_id": event_id,
            "prompt": prompt,
        }


    @router.patch("/events/{event_id}/checklist/{item_id}")
    def update_event_checklist(
        event_id: int,
        item_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        row = (
            db.query(BoxingEventChecklist)
            .filter(
                BoxingEventChecklist.id == item_id,
                BoxingEventChecklist.event_id == event_id,
            )
            .first()
        )

        if not row:
            raise HTTPException(
                status_code=404,
                detail="Checklist item not found",
            )

        allowed_statuses = {
            "not_started",
            "in_progress",
            "submitted",
            "complete",
            "needs_attention",
        }

        if "status" in data:
            status = str(data.get("status") or "").strip()

            if status not in allowed_statuses:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid checklist status",
                )

            row.status = status

        if "due_date" in data:
            row.due_date = str(
                data.get("due_date") or ""
            ).strip()

        if "assigned_to" in data:
            row.assigned_to = str(
                data.get("assigned_to") or ""
            ).strip()

        if "notes" in data:
            row.notes = str(
                data.get("notes") or ""
            ).strip()

        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "status": row.status,
            "due_date": row.due_date,
            "assigned_to": row.assigned_to,
            "notes": row.notes,
        }


    @router.post("/events")
    def create_event(data: EventCreate, db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        require_staff(user)
        if db.query(BoxingEvent).filter(BoxingEvent.slug == data.slug).first():
            raise HTTPException(status_code=400, detail="Event slug already exists")
        row = BoxingEvent(**data.model_dump())
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"id": row.id, "slug": row.slug, "name": row.name}

    @router.get("/match/{fighter_id}")
    def find_matches(
        fighter_id: int,
        event_id: int | None = None,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)
        base, matches = ranked_matches(db, fighter_id, event_id)
        if not base:
            raise HTTPException(status_code=404, detail="Fighter not found")
        return {"fighter": base, "event_id": event_id, "matches": matches}

    @router.get("/bouts/{bout_id}/contracts")
    def list_bout_contracts(
        bout_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        rows = (
            db.query(BoxingContract)
            .filter(BoxingContract.bout_id == bout_id)
            .order_by(BoxingContract.id.asc())
            .all()
        )

        return [
            {
                "id": row.id,
                "bout_id": row.bout_id,
                "fighter_id": row.fighter_id,
                "opponent_id": row.opponent_id,
                "corner": row.corner,
                "contract_date": row.contract_date,
                "boxer_name": row.boxer_name,
                "boxer_federal_id": row.boxer_federal_id,
                "boxer_address": row.boxer_address,
                "boxer_phone": row.boxer_phone,
                "boxer_manager": row.boxer_manager,
                "opponent_name": row.opponent_name,
                "rounds": row.rounds,
                "maximum_weight": row.maximum_weight,
                "event_name": row.event_name,
                "event_date": row.event_date,
                "venue": row.venue,
                "venue_address": row.venue_address,
                "promoter_name": row.promoter_name,
                "promoter_address": row.promoter_address,
                "promoter_phone": row.promoter_phone,
                "promoter_matchmaker": row.promoter_matchmaker,
                "gross_purse": row.gross_purse,
                "travel_type": row.travel_type,
                "travel_paid_by": row.travel_paid_by,
                "travel_expense": row.travel_expense,
                "hotel_provided": row.hotel_provided,
                "hotel_name": row.hotel_name,
                "hotel_nights": row.hotel_nights,
                "per_diem_daily": row.per_diem_daily,
                "per_diem_days": row.per_diem_days,
                "per_diem_total": row.per_diem_total,
                "deductions": row.deductions,
                "boxer_paid": row.boxer_paid,
                "additional_terms": contract_terms(row.additional_terms),
                "cancellation_pay": row.cancellation_pay,
                "status": row.status,
            }
            for row in rows
        ]



    # ============================================================
    # CONTRACT TEMPLATE MANAGER
    # ============================================================

    DEFAULT_BOUT_CONTRACT_SECTIONS = {
        "bout_terms": (
            "Boxer agrees to participate in a {{rounds}} round bout "
            "against {{opponent_name}} at the maximum weight of "
            "{{maximum_weight}} pounds. The event will be held on "
            "{{event_date}} at {{venue}}, located at {{venue_address}}. "
            "Boxers will be paid after the final bout of the evening."
        ),
        "release": (
            "Boxer hereby releases the Promoter, sponsors, and the "
            "State of Oklahoma, or any agent, representative or employee "
            "thereof, from any and all claims for liability, known or "
            "unknown at this time, arising from injuries, mental and "
            "physical, which may be sustained by Boxer during "
            "participation in this event."
        ),
        "failure_to_appear": (
            "Failure to appear: If a boxer signs a contract and fails "
            "to appear at an event, Boxer will be suspended for a period "
            "of 90 days unless documentation of extenuating circumstances "
            "is provided and approved by the Commission."
        ),
        "other_event_restriction": (
            "Boxer agrees not to participate in another event within "
            "30 days of this event unless approved by the "
            "promoter/matchmaker."
        ),
        "cancellation": (
            "In the event the opponent fails to appear or the event is "
            "canceled due to no fault of the contestant named herein, "
            "promoter will pay the contestant ${{cancellation_pay}}."
        ),
    }


    def _template_sections(row):
        import json

        if not row:
            return dict(DEFAULT_BOUT_CONTRACT_SECTIONS)

        try:
            body = json.loads(
                row.sections_json or "{}"
            )
        except Exception:
            body = {}

        result = dict(
            DEFAULT_BOUT_CONTRACT_SECTIONS
        )

        if isinstance(body, dict):
            for key in result:
                if key in body:
                    result[key] = str(
                        body.get(key) or ""
                    )

        return result


    def _template_snapshot_json(sections):
        import json

        clean = {}

        for key, default in (
            DEFAULT_BOUT_CONTRACT_SECTIONS.items()
        ):
            clean[key] = str(
                sections.get(key, default)
                if isinstance(sections, dict)
                else default
            )

        return json.dumps(
            clean,
            ensure_ascii=False,
            sort_keys=True,
        )


    def _active_bout_contract_template(db):
        return (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
                BoxingContractTemplateVersion.status
                == "published",
                BoxingContractTemplateVersion.is_active
                == True,
            )
            .order_by(
                BoxingContractTemplateVersion.version.desc()
            )
            .first()
        )


    def _ensure_bout_contract_template(
        db,
        user_id=None,
    ):
        current = _active_bout_contract_template(
            db
        )

        if current:
            return current

        row = BoxingContractTemplateVersion(
            template_key="bout-agreement",
            template_name=(
                "Professional Boxing Bout Agreement"
            ),
            version=1,
            status="published",
            is_active=True,
            sections_json=_template_snapshot_json(
                DEFAULT_BOUT_CONTRACT_SECTIONS
            ),
            created_by_user_id=user_id,
            published_at=datetime.utcnow(),
        )

        db.add(row)
        # Offer conversion owns one transaction, including the initial template.
        if db.info.get("defer_contract_commit"):
            db.flush()
        else:
            db.commit()
        db.refresh(row)

        return row


    def _contract_is_signed(db, contract):
        if not contract:
            return False

        signature = (
            db.query(BoxingContractSignature)
            .filter(
                BoxingContractSignature.contract_id
                == contract.id
            )
            .first()
        )

        if signature:
            return True

        if getattr(
            contract,
            "docusign_signed_at",
            None,
        ):
            return True

        if str(
            getattr(
                contract,
                "docusign_status",
                "",
            )
            or ""
        ).lower() == "completed":
            return True

        if getattr(
            contract,
            "adobe_signed_at",
            None,
        ):
            return True

        if str(
            getattr(
                contract,
                "adobe_status",
                "",
            )
            or ""
        ).upper() == "SIGNED":
            return True

        return (
            str(contract.status or "").lower()
            == "signed"
        )


    def _template_row_dict(row):
        sections = _template_sections(row)

        return {
            "id": row.id,
            "template_key": row.template_key,
            "template_name": row.template_name,
            "version": row.version,
            "status": row.status,
            "is_active": bool(row.is_active),
            "sections": sections,
            "created_at": row.created_at,
            "published_at": row.published_at,
        }


    @router.get("/contract-templates/bout-agreement")
    def get_bout_contract_template(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        active = _ensure_bout_contract_template(
            db,
            getattr(user, "id", None),
        )

        draft = (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
                BoxingContractTemplateVersion.status
                == "draft",
            )
            .order_by(
                BoxingContractTemplateVersion.version.desc(),
                BoxingContractTemplateVersion.id.desc(),
            )
            .first()
        )

        versions = (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement"
            )
            .order_by(
                BoxingContractTemplateVersion.version.desc(),
                BoxingContractTemplateVersion.id.desc(),
            )
            .all()
        )

        return {
            "active": _template_row_dict(active),
            "draft": (
                _template_row_dict(draft)
                if draft
                else None
            ),
            "versions": [
                _template_row_dict(row)
                for row in versions
            ],
            "merge_fields": [
                "{{fighter_name}}",
                "{{opponent_name}}",
                "{{event_name}}",
                "{{event_date}}",
                "{{venue}}",
                "{{venue_address}}",
                "{{rounds}}",
                "{{maximum_weight}}",
                "{{gross_purse}}",
                "{{ticket_commission}}",
                "{{cancellation_pay}}",
                "{{promoter_name}}",
                "{{promoter_matchmaker}}",
            ],
        }


    @router.post("/contract-templates/bout-agreement/draft")
    def save_bout_contract_template_draft(
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        active = _ensure_bout_contract_template(
            db,
            getattr(user, "id", None),
        )

        sections = data.get("sections") or {}

        draft = (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
                BoxingContractTemplateVersion.status
                == "draft",
            )
            .order_by(
                BoxingContractTemplateVersion.id.desc()
            )
            .first()
        )

        if not draft:
            draft = BoxingContractTemplateVersion(
                template_key="bout-agreement",
                template_name=(
                    "Professional Boxing Bout Agreement"
                ),
                version=int(active.version or 1) + 1,
                status="draft",
                is_active=False,
                created_by_user_id=getattr(
                    user,
                    "id",
                    None,
                ),
            )
            db.add(draft)

        draft.sections_json = (
            _template_snapshot_json(sections)
        )

        db.commit()
        db.refresh(draft)

        return {
            "ok": True,
            "draft": _template_row_dict(draft),
        }


    @router.post("/contract-templates/bout-agreement/publish")
    def publish_bout_contract_template(
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        current = _ensure_bout_contract_template(
            db,
            getattr(user, "id", None),
        )

        sections = data.get("sections") or {}
        apply_to = str(
            data.get("apply_to")
            or "future"
        ).strip().lower()

        if apply_to not in {
            "future",
            "unsigned",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    "apply_to must be future or unsigned"
                ),
            )

        highest = (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement"
            )
            .order_by(
                BoxingContractTemplateVersion.version.desc()
            )
            .first()
        )

        next_version = (
            int(highest.version or 0) + 1
            if highest
            else 1
        )

        (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
                BoxingContractTemplateVersion.is_active
                == True,
            )
            .update(
                {
                    BoxingContractTemplateVersion.is_active:
                        False
                },
                synchronize_session=False,
            )
        )

        snapshot = _template_snapshot_json(
            sections
        )

        row = BoxingContractTemplateVersion(
            template_key="bout-agreement",
            template_name=(
                "Professional Boxing Bout Agreement"
            ),
            version=next_version,
            status="published",
            is_active=True,
            sections_json=snapshot,
            created_by_user_id=getattr(
                user,
                "id",
                None,
            ),
            published_at=datetime.utcnow(),
        )

        db.add(row)

        # Remove obsolete draft after publishing.
        (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
                BoxingContractTemplateVersion.status
                == "draft",
            )
            .delete(
                synchronize_session=False
            )
        )

        updated = 0
        preserved = 0

        if apply_to == "unsigned":
            contracts = (
                db.query(BoxingContract)
                .all()
            )

            for contract in contracts:
                if _contract_is_signed(
                    db,
                    contract,
                ):
                    preserved += 1
                    continue

                contract.template_version = (
                    f"bout-agreement-v{next_version}"
                )

                contract.template_snapshot = (
                    snapshot
                )

                updated += 1

        db.commit()
        db.refresh(row)

        return {
            "ok": True,
            "published": _template_row_dict(row),
            "contracts_updated": updated,
            "signed_contracts_preserved": preserved,
            "apply_to": apply_to,
        }


    @router.post(
        "/contract-templates/bout-agreement/restore/{version_id}"
    )
    def restore_bout_contract_template(
        version_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        source = (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.id
                == version_id,
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
            )
            .first()
        )

        if not source:
            raise HTTPException(
                status_code=404,
                detail="Template version not found",
            )

        highest = (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement"
            )
            .order_by(
                BoxingContractTemplateVersion.version.desc()
            )
            .first()
        )

        next_version = (
            int(highest.version or 0) + 1
            if highest
            else 1
        )

        (
            db.query(BoxingContractTemplateVersion)
            .filter(
                BoxingContractTemplateVersion.template_key
                == "bout-agreement",
                BoxingContractTemplateVersion.is_active
                == True,
            )
            .update(
                {
                    BoxingContractTemplateVersion.is_active:
                        False
                },
                synchronize_session=False,
            )
        )

        row = BoxingContractTemplateVersion(
            template_key="bout-agreement",
            template_name=source.template_name,
            version=next_version,
            status="published",
            is_active=True,
            sections_json=source.sections_json,
            created_by_user_id=getattr(
                user,
                "id",
                None,
            ),
            published_at=datetime.utcnow(),
        )

        db.add(row)
        db.commit()
        db.refresh(row)

        return {
            "ok": True,
            "published": _template_row_dict(row),
        }


    def update_contract_per_diem(db, contract):
        if (not contract.per_diem_daily and not contract.per_diem_days
                and contract.per_diem_total and db.get(SlotQuote, contract.bout_id)):
            return  # Preserve an aggregate slot amount when no daily schedule was supplied.
        contract.per_diem_total = round(
            float(contract.per_diem_daily or 0) * int(contract.per_diem_days or 0), 2
        )

    def apply_arrangement(db, contract, data, bout):
        previous = contract.additional_terms or ""
        try:
            terms = compose_terms(previous, data)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        allocated = bool(read_terms(terms)[0])
        was_allocated = bool(read_terms(previous)[0])
        from .deductions import locked
        if contract.id and (allocated or was_allocated or terms != previous or "fighter_terms" in data):
            if locked(db, contract) or _contract_is_signed(db, contract) or str(contract.status).lower() in (
                "sent", "delivered", "pending_signature", "completed"
            ):
                raise HTTPException(409, "Create a new draft before changing a sent or signed agreement.")
        if allocated or was_allocated:
            corner = contract.corner
            if not bout or corner not in ("red", "blue") or getattr(bout, f"{corner}_fighter_id") != contract.fighter_id:
                raise HTTPException(409, "Fighter assignment changed. Reload the fight card.")
            if allocated:
                setattr(bout, f"{corner}_purse", 1.0)
            contract.gross_purse = getattr(bout, f"{corner}_purse") or 0
        contract.additional_terms = terms


    @router.post("/bouts/{bout_id}/contracts/{corner}")
    def generate_bout_contract(
        bout_id: int,
        corner: str,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        corner = str(corner or "").lower().strip()

        if corner not in ("red", "blue"):
            raise HTTPException(
                status_code=400,
                detail="Corner must be red or blue",
            )

        bout = (
            db.query(BoxingBout)
            .filter(BoxingBout.id == bout_id)
            .first()
        )

        if not bout:
            raise HTTPException(
                status_code=404,
                detail="Bout not found",
            )

        if not bout.event_id:
            raise HTTPException(
                status_code=400,
                detail="Bout must be assigned to an event",
            )

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == bout.event_id)
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        if corner == "red":
            fighter_id = bout.red_fighter_id
            opponent_id = bout.blue_fighter_id
            purse = bout.red_purse or 0
        else:
            fighter_id = bout.blue_fighter_id
            opponent_id = bout.red_fighter_id
            purse = bout.blue_purse or 0

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        opponent = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == opponent_id)
            .first()
        )

        if not fighter or not opponent:
            raise HTTPException(
                status_code=404,
                detail="Fighter information missing",
            )

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.bout_id == bout.id,
                BoxingContract.fighter_id == fighter.id,
            )
            .order_by(BoxingContract.id.desc())
            .first()
        )

        new_contract = contract is None
        if not contract:
            contract = BoxingContract(
                event_id=event.id,
                bout_id=bout.id,
                fighter_id=fighter.id,
                opponent_id=opponent.id,
                corner=corner,
            )
            db.add(contract)

        now = datetime.utcnow()

        contract.contract_date = str(
            data.get("contract_date")
            or now.strftime("%m/%d/%Y")
        )

        contract.boxer_name = fighter.legal_name or ""
        contract.boxer_federal_id = (
            getattr(fighter, "federal_id_number", "")
            or ""
        )

        address_parts = [
            getattr(fighter, "address", "") or "",
            fighter.city or "",
            fighter.state or "",
            fighter.country or "",
        ]

        contract.boxer_address = ", ".join(
            part.strip()
            for part in address_parts
            if str(part).strip()
        )

        contract.boxer_phone = fighter.phone or ""
        contract.boxer_manager = (
            getattr(fighter, "manager_name", "")
            or ""
        )

        contract.opponent_name = opponent.legal_name or ""

        contract.rounds = int(
            data.get("rounds")
            or bout.rounds
            or 4
        )

        final_bout_weight = (
            float(data.get("maximum_weight"))
            if data.get("maximum_weight") not in ("", None)
            else bout.weight_agreed
        )

        if final_bout_weight is not None:
            # The negotiated contract weight becomes the
            # authoritative weight for this entire bout.
            bout.weight_agreed = final_bout_weight

        contract.maximum_weight = final_bout_weight

        contract.event_name = event.name or ""
        contract.event_date = event.event_date or ""
        contract.venue = event.venue or ""
        contract.venue_address = event.venue_address or ""

        contract.promoter_name = str(
            data.get("promoter_name")
            or "Maurice Williams"
        ).strip()

        contract.promoter_address = str(
            data.get("promoter_address")
            or ""
        ).strip()

        contract.promoter_phone = str(
            data.get("promoter_phone")
            or "651-239-0916"
        ).strip()

        contract.promoter_matchmaker = str(
            data.get("promoter_matchmaker")
            or "Maurice Williams"
        ).strip()

        contract.gross_purse = float(
            data.get("gross_purse")
            if data.get("gross_purse") not in ("", None)
            else purse
        )

        ticket_commission = data.get(
            "ticket_commission_percent"
        )

        if ticket_commission in ("", None):
            ticket_commission = (
                getattr(
                    contract,
                    "ticket_commission_percent",
                    0,
                )
                or 0
            )

        ticket_commission = float(ticket_commission)

        if ticket_commission < 0 or ticket_commission > 100:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Ticket sales commission must be "
                    "between 0% and 100%"
                ),
            )

        contract.ticket_commission_percent = (
            ticket_commission
        )

        contract.travel_type = str(
            data.get("travel_type") or ""
        ).strip()

        contract.travel_paid_by = str(
            data.get("travel_paid_by") or ""
        ).strip()

        contract.travel_expense = float(
            data.get("travel_expense") or 0
        )

        contract.hotel_provided = str(
            data.get("hotel_provided") or ""
        ).strip()

        contract.hotel_name = str(
            data.get("hotel_name") or ""
        ).strip()

        contract.hotel_nights = int(
            float(data.get("hotel_nights") or 0)
        )

        contract.per_diem_daily = float(
            data.get("per_diem_daily") or 0
        )

        contract.per_diem_days = int(
            float(data.get("per_diem_days") or 0)
        )

        update_contract_per_diem(db, contract)

        from .deductions import recorded_total
        recorded = recorded_total(db, contract)
        contract.deductions = recorded if recorded is not None else float(data.get("deductions") or 0)

        apply_arrangement(db, contract, data, bout)
        if new_contract:
            apply_new_contract_quote(db, bout, corner, contract)
        contract.boxer_paid = (
            contract.gross_purse
            + contract.travel_expense
            + contract.per_diem_total
            - contract.deductions
        )

        active_template = (
            _ensure_bout_contract_template(
                db,
                getattr(user, "id", None),
            )
        )

        contract.template_version = (
            f"bout-agreement-v{active_template.version}"
        )

        contract.template_snapshot = (
            active_template.sections_json or ""
        )

        contract.cancellation_pay = float(
            data.get("cancellation_pay") or 0
        )

        contract.status = str(
            data.get("status")
            or "generated"
        )

        if db.info.get("defer_contract_commit"):
            db.flush()
        else:
            db.commit()

        db.refresh(contract)

        from .deductions import pdf_deductions
        return {
            **editor_fields(contract),
            "deduction_summary": pdf_deductions(db, contract),
            "id": contract.id,
            "bout_id": contract.bout_id,
            "fighter_id": contract.fighter_id,
            "opponent_id": contract.opponent_id,
            "corner": contract.corner,
            "contract_date": contract.contract_date,
            "boxer_name": contract.boxer_name,
            "boxer_federal_id": contract.boxer_federal_id,
            "boxer_address": contract.boxer_address,
            "boxer_phone": contract.boxer_phone,
            "boxer_manager": contract.boxer_manager,
            "opponent_name": contract.opponent_name,
            "rounds": contract.rounds,
            "maximum_weight": contract.maximum_weight,
            "weight_agreed": bout.weight_agreed,
            "event_name": contract.event_name,
            "event_date": contract.event_date,
            "venue": contract.venue,
            "venue_address": contract.venue_address,
            "promoter_name": contract.promoter_name,
            "promoter_address": contract.promoter_address,
            "promoter_phone": contract.promoter_phone,
            "promoter_matchmaker": contract.promoter_matchmaker,
            "gross_purse": contract.gross_purse,
            "ticket_commission_percent":
                contract.ticket_commission_percent or 0,
            "travel_type": contract.travel_type,
            "travel_paid_by": contract.travel_paid_by,
            "travel_expense": contract.travel_expense,
            "hotel_provided": contract.hotel_provided,
            "hotel_name": contract.hotel_name,
            "hotel_nights": contract.hotel_nights,
            "per_diem_daily": contract.per_diem_daily,
            "per_diem_days": contract.per_diem_days,
            "per_diem_total": contract.per_diem_total,
            "deductions": contract.deductions,
            "boxer_paid": contract.boxer_paid,
            "additional_terms": contract_terms(contract.additional_terms),
            "cancellation_pay": contract.cancellation_pay,
            "template_version":
                contract.template_version or "",
            "template_snapshot":
                contract.template_snapshot or "",
            "status": contract.status,
        }



    @router.patch("/contracts/{contract_id}/terms")
    def save_contract_terms(
        contract_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(BoxingContract.id == contract_id)
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found.",
            )

        commission_raw = data.get(
            "ticket_commission_percent",
            contract.ticket_commission_percent or 0,
        )

        try:
            commission = float(
                commission_raw
                if commission_raw not in ("", None)
                else 0
            )
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="Ticket commission must be a number.",
            )

        if commission < 0 or commission > 100:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Ticket sales commission must be "
                    "between 0% and 100%."
                ),
            )

        contract.ticket_commission_percent = commission

        contract.travel_type = str(
            data.get(
                "travel_type",
                contract.travel_type or "",
            )
            or ""
        ).strip()

        contract.travel_paid_by = str(
            data.get(
                "travel_paid_by",
                contract.travel_paid_by or "",
            )
            or ""
        ).strip()

        try:
            contract.travel_expense = float(
                data.get(
                    "travel_expense",
                    contract.travel_expense or 0,
                )
                or 0
            )

            contract.hotel_nights = int(
                float(
                    data.get(
                        "hotel_nights",
                        contract.hotel_nights or 0,
                    )
                    or 0
                )
            )

            contract.per_diem_daily = float(
                data.get(
                    "per_diem_daily",
                    contract.per_diem_daily or 0,
                )
                or 0
            )

            contract.per_diem_days = int(
                float(
                    data.get(
                        "per_diem_days",
                        contract.per_diem_days or 0,
                    )
                    or 0
                )
            )
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Travel, hotel nights, and per diem "
                    "values must be valid numbers."
                ),
            )

        contract.hotel_provided = str(
            data.get(
                "hotel_provided",
                contract.hotel_provided or "",
            )
            or ""
        ).strip()

        contract.hotel_name = str(
            data.get(
                "hotel_name",
                contract.hotel_name or "",
            )
            or ""
        ).strip()

        update_contract_per_diem(db, contract)

        apply_arrangement(db, contract, data, db.get(BoxingBout, contract.bout_id))
        contract.boxer_paid = (
            (contract.gross_purse or 0) + (contract.travel_expense or 0)
            + contract.per_diem_total - (contract.deductions or 0)
        )

        db.commit()
        db.refresh(contract)

        return {
            "ok": True,
            "message": "Contract terms saved.",
            "contract": {
                "additional_terms": contract_terms(contract.additional_terms),
                **editor_fields(contract),
                "gross_purse": contract.gross_purse,
                "boxer_paid": contract.boxer_paid,
                "id": contract.id,
                "ticket_commission_percent":
                    contract.ticket_commission_percent or 0,
                "travel_type":
                    contract.travel_type or "",
                "travel_paid_by":
                    contract.travel_paid_by or "",
                "travel_expense":
                    contract.travel_expense or 0,
                "hotel_provided":
                    contract.hotel_provided or "",
                "hotel_name":
                    contract.hotel_name or "",
                "hotel_nights":
                    contract.hotel_nights or 0,
                "per_diem_daily":
                    contract.per_diem_daily or 0,
                "per_diem_days":
                    contract.per_diem_days or 0,
                "per_diem_total":
                    contract.per_diem_total or 0,
                "adobe_status":
                    contract.adobe_status or "",
            },
        }


    @router.get("/contracts/{contract_id}/official-pdf")
    def download_official_contract_pdf(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(BoxingContract.id == contract_id)
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == contract.fighter_id
            )
            .first()
        )

        opponent = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == contract.opponent_id
            )
            .first()
        )

        event = (
            db.query(BoxingEvent)
            .filter(
                BoxingEvent.id == contract.event_id
            )
            .first()
        )

        bout = (
            db.query(BoxingBout)
            .filter(
                BoxingBout.id == contract.bout_id
            )
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Contract fighter not found",
            )

        if not opponent:
            raise HTTPException(
                status_code=404,
                detail="Contract opponent not found",
            )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Contract event not found",
            )

        from .deductions import pdf_deductions
        pdf_bytes = build_official_contract_pdf(
            contract=contract,
            fighter=fighter,
            opponent=opponent,
            event=event,
            bout=bout,
            deduction_summary=pdf_deductions(db, contract),
        )

        safe_boxer = (
            fighter.legal_name or "fighter"
        ).replace(" ", "-")

        filename = (
            f"{safe_boxer}-contract-{contract.id}.pdf"
        )

        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition":
                    f'inline; filename="{filename}"',
                "Cache-Control":
                    "private, no-store, max-age=0",
                "X-Content-Type-Options":
                    "nosniff",
            },
        )


    @router.post("/contracts/{contract_id}/docusign/send")
    def send_contract_with_docusign(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        import base64
        import requests
        from datetime import datetime

        contract = (
            db.query(BoxingContract)
            .filter(BoxingContract.id == contract_id)
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == contract.fighter_id
            )
            .first()
        )

        opponent = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == contract.opponent_id
            )
            .first()
        )

        event = (
            db.query(BoxingEvent)
            .filter(
                BoxingEvent.id == contract.event_id
            )
            .first()
        )

        bout = (
            db.query(BoxingBout)
            .filter(
                BoxingBout.id == contract.bout_id
            )
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Contract fighter not found",
            )

        if not opponent:
            raise HTTPException(
                status_code=404,
                detail="Contract opponent not found",
            )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Contract event not found",
            )

        fighter_email = str(
            getattr(fighter, "email", "") or ""
        ).strip()

        if not fighter_email:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Fighter must have an email address "
                    "before sending with DocuSign."
                ),
            )

        if str(
            getattr(
                contract,
                "docusign_envelope_id",
                "",
            )
            or ""
        ).strip():
            raise HTTPException(
                status_code=409,
                detail=(
                    "This contract already has a "
                    "DocuSign envelope."
                ),
            )

        token = _docusign_access_token()
        api_base = _docusign_api_base()

        from .deductions import pdf_deductions
        pdf_bytes = build_official_contract_pdf(
            contract=contract,
            fighter=fighter,
            opponent=opponent,
            event=event,
            bout=bout,
            deduction_summary=pdf_deductions(db, contract, for_signing=True),
        )

        fighter_name = str(
            fighter.legal_name
            or contract.boxer_name
            or "Fighter"
        ).strip()

        event_name = str(
            getattr(event, "name", "")
            or getattr(event, "event_name", "")
            or contract.event_name
            or "TNG Boxing"
        ).strip()

        encoded_pdf = base64.b64encode(
            pdf_bytes
        ).decode("ascii")

        payload = {
            "emailSubject":
                f"{event_name} - TNG Boxing Bout Contract",

            "documents": [
                {
                    "documentBase64":
                        encoded_pdf,
                    "name":
                        f"{fighter_name}-contract-{contract.id}.pdf",
                    "fileExtension":
                        "pdf",
                    "documentId":
                        "1",
                }
            ],

            "recipients": {
                "signers": [
                    {
                        "email":
                            fighter_email,
                        "name":
                            fighter_name,
                        "recipientId":
                            "1",
                        "routingOrder":
                            "1",
                        "clientUserId":
                            f"tng-fighter-{fighter.id}",

                        "tabs": {
                            "initialHereTabs": [
                                {
                                    "anchorString":
                                        "{{TNGInitials1_es_:signer1:initials}}",
                                    "anchorIgnoreIfNotPresent":
                                        "false",
                                },
                                {
                                    "anchorString":
                                        "{{TNGInitials2_es_:signer1:initials}}",
                                    "anchorIgnoreIfNotPresent":
                                        "false",
                                },
                            ],

                            "signHereTabs": [
                                {
                                    "anchorString":
                                        "{{TNGSignature_es_:signer1:signature}}",
                                    "anchorIgnoreIfNotPresent":
                                        "false",
                                }
                            ],
                        },
                    }
                ]
            },

            "status": "sent",
        }

        response = requests.post(
            f"{api_base}/envelopes",
            headers=_docusign_headers(token),
            json=payload,
            timeout=15,
        )

        if not response.ok:
            raise HTTPException(
                status_code=502,
                detail=(
                    "DocuSign envelope creation failed: "
                    + _docusign_error(
                        response,
                        "Could not create DocuSign envelope.",
                    )
                ),
            )

        body = response.json()

        envelope_id = str(
            body.get("envelopeId") or ""
        ).strip()

        if not envelope_id:
            raise HTTPException(
                status_code=502,
                detail=(
                    "DocuSign did not return "
                    "an envelope ID."
                ),
            )

        now = datetime.utcnow()

        contract.signature_provider = "docusign"
        contract.docusign_envelope_id = envelope_id
        contract.docusign_status = str(
            body.get("status") or "sent"
        ).strip()
        contract.docusign_sent_at = now
        contract.docusign_last_synced_at = now

        db.commit()
        db.refresh(contract)

        return {
            "ok": True,
            "contract_id": contract.id,
            "signature_provider": "docusign",
            "envelope_id":
                contract.docusign_envelope_id,
            "status":
                contract.docusign_status,
            "message":
                "Contract sent through DocuSign.",
        }


    @router.post("/contracts/{contract_id}/docusign/sync")
    def sync_docusign_contract(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        import requests
        from datetime import datetime

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        envelope_id = str(
            getattr(
                contract,
                "docusign_envelope_id",
                "",
            )
            or ""
        ).strip()

        if not envelope_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This contract has not been sent "
                    "through DocuSign."
                ),
            )

        token = _docusign_access_token()
        api_base = _docusign_api_base()

        response = requests.get(
            (
                f"{api_base}/envelopes/"
                f"{envelope_id}"
            ),
            headers=_docusign_headers(token),
            timeout=10,
        )

        if not response.ok:
            docusign_error = _docusign_error(
                response,
                "Could not sync DocuSign envelope.",
            )

            print(
                "DOCUSIGN SYNC ERROR "
                f"contract={contract.id} "
                f"envelope={envelope_id} "
                f"status={response.status_code}: "
                f"{docusign_error}",
                flush=True,
            )

            raise HTTPException(
                status_code=502,
                detail=(
                    "DocuSign envelope sync failed: "
                    + docusign_error
                ),
            )

        body = response.json()

        status = str(
            body.get("status") or ""
        ).strip().lower()

        now = datetime.utcnow()

        if status:
            contract.docusign_status = status

        contract.docusign_last_synced_at = now

        imported_pdf = False

        if status == "completed":
            pdf_response = requests.get(
                (
                    f"{api_base}/envelopes/"
                    f"{envelope_id}/documents/combined"
                ),
                headers={
                    "Authorization":
                        f"Bearer {token}",
                    "Accept":
                        "application/pdf",
                },
                timeout=15,
            )

            if not pdf_response.ok:
                raise HTTPException(
                    status_code=502,
                    detail=(
                        "Could not download completed "
                        "DocuSign contract: "
                        + _docusign_error(
                            pdf_response,
                            "DocuSign PDF download failed.",
                        )
                    ),
                )

            pdf_bytes = pdf_response.content

            if (
                not pdf_bytes
                or not pdf_bytes.startswith(b"%PDF")
            ):
                raise HTTPException(
                    status_code=502,
                    detail=(
                        "DocuSign did not return "
                        "a valid signed PDF."
                    ),
                )

            document = (
                db.query(BoxingSignedContractDocument)
                .filter(
                    BoxingSignedContractDocument.contract_id
                    == contract.id
                )
                .first()
            )

            if not document:
                document = BoxingSignedContractDocument(
                    contract_id=contract.id,
                )
                db.add(document)

            document.file_name = (
                f"contract-{contract.id}-"
                "docusign-signed.pdf"
            )

            document.content_type = (
                "application/pdf"
            )

            document.file_size = len(
                pdf_bytes
            )

            document.file_data = pdf_bytes
            document.source = "docusign"
            document.uploaded_by_user_id = None
            document.uploaded_by_name = "DocuSign"
            document.uploaded_at = now

            contract.signature_provider = (
                "docusign"
            )

            contract.docusign_signed_at = (
                contract.docusign_signed_at
                or now
            )

            # Keep the existing TNGOS workflow
            # consistent with signed contracts.
            contract.status = "signed"

            imported_pdf = True

        elif status in {
            "voided",
            "declined",
            "deleted",
        }:
            contract.status = status

        db.commit()
        db.refresh(contract)

        return {
            "ok": True,
            "contract_id":
                contract.id,
            "envelope_id":
                envelope_id,
            "status":
                contract.docusign_status,
            "signed":
                contract.docusign_status
                == "completed",
            "signed_pdf_imported":
                imported_pdf,
            "signed_at":
                contract.docusign_signed_at,
        }


    @router.get("/contracts/{contract_id}/docusign/status")
    def get_docusign_contract_status(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        return {
            "contract_id":
                contract.id,
            "signature_provider":
                contract.signature_provider
                or "tng",
            "envelope_id":
                getattr(
                    contract,
                    "docusign_envelope_id",
                    "",
                )
                or "",
            "status":
                getattr(
                    contract,
                    "docusign_status",
                    "",
                )
                or "",
            "sent":
                bool(
                    getattr(
                        contract,
                        "docusign_envelope_id",
                        "",
                    )
                ),
            "signed_at":
                getattr(
                    contract,
                    "docusign_signed_at",
                    None,
                ),
        }


    @router.post("/contracts/{contract_id}/adobe/send")
    def send_contract_with_adobe(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        import requests
        from datetime import datetime

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id
                == contract.fighter_id
            )
            .first()
        )

        opponent = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id
                == contract.opponent_id
            )
            .first()
        )

        event = (
            db.query(BoxingEvent)
            .filter(
                BoxingEvent.id
                == contract.event_id
            )
            .first()
        )

        bout = (
            db.query(BoxingBout)
            .filter(
                BoxingBout.id
                == contract.bout_id
            )
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Contract fighter not found",
            )

        fighter_email = str(
            getattr(fighter, "email", "") or ""
        ).strip()

        if not fighter_email:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Fighter must have an email address "
                    "before sending with Adobe Sign."
                ),
            )

        if not opponent:
            raise HTTPException(
                status_code=404,
                detail="Contract opponent not found",
            )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Contract event not found",
            )

        # Avoid accidentally creating duplicate
        # live Adobe agreements.
        existing_agreement_id = str(
            getattr(
                contract,
                "adobe_agreement_id",
                "",
            )
            or ""
        ).strip()

        if existing_agreement_id:
            raise HTTPException(
                status_code=409,
                detail=(
                    "This contract already has an "
                    "Adobe Sign agreement. Use status "
                    "or signing-url instead of sending "
                    "another agreement."
                ),
            )

        token = _adobe_sign_access_token()
        api_base = _adobe_sign_api_base(token)

        from .deductions import pdf_deductions
        pdf_bytes = build_official_contract_pdf(
            contract=contract,
            fighter=fighter,
            opponent=opponent,
            event=event,
            bout=bout,
            deduction_summary=pdf_deductions(db, contract, for_signing=True),
        )

        safe_name = (
            str(
                getattr(
                    fighter,
                    "legal_name",
                    "fighter",
                )
                or "fighter"
            )
            .strip()
            .replace(" ", "-")
        )

        filename = (
            f"{safe_name}-contract-{contract.id}.pdf"
        )

        # --------------------------------------------------
        # 1. Upload PDF as transient document
        # --------------------------------------------------

        transient_response = requests.post(
            (
                f"{api_base}"
                "/api/rest/v6/transientDocuments"
            ),
            headers=_adobe_sign_headers(token),
            files={
                "File": (
                    filename,
                    pdf_bytes,
                    "application/pdf",
                )
            },
            timeout=15,
        )

        if not transient_response.ok:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Adobe transient document upload failed: "
                    + _adobe_sign_error(
                        transient_response,
                        "Adobe PDF upload failed.",
                    )
                ),
            )

        transient_body = (
            transient_response.json()
        )

        transient_id = str(
            transient_body.get(
                "transientDocumentId",
                "",
            )
            or ""
        ).strip()

        if not transient_id:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Adobe Sign did not return a "
                    "transientDocumentId."
                ),
            )

        # --------------------------------------------------
        # 2. Create Adobe agreement
        # --------------------------------------------------

        event_name = (
            str(
                getattr(
                    event,
                    "name",
                    "",
                )
                or getattr(
                    event,
                    "event_name",
                    "",
                )
                or "TNG Boxing"
            ).strip()
        )

        agreement_name = (
            f"{event_name} - "
            f"{getattr(fighter, 'legal_name', 'Fighter')} "
            "Bout Contract"
        )

        agreement_payload = {
            "fileInfos": [
                {
                    "transientDocumentId":
                        transient_id,
                }
            ],
            "name": agreement_name,
            "participantSetsInfo": [
                {
                    "memberInfos": [
                        {
                            "email":
                                fighter_email,
                        }
                    ],
                    "order": 1,
                    "role": "SIGNER",
                }
            ],
            "signatureType": "ESIGN",
            "state": "IN_PROCESS",
        }

        agreement_response = requests.post(
            (
                f"{api_base}"
                "/api/rest/v6/agreements"
            ),
            headers={
                **_adobe_sign_headers(token),
                "Content-Type":
                    "application/json",
            },
            json=agreement_payload,
            timeout=15,
        )

        if not agreement_response.ok:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Adobe agreement creation failed: "
                    + _adobe_sign_error(
                        agreement_response,
                        "Could not create Adobe agreement.",
                    )
                ),
            )

        agreement_body = (
            agreement_response.json()
        )

        agreement_id = str(
            agreement_body.get("id") or ""
        ).strip()

        if not agreement_id:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Adobe Sign did not return an "
                    "agreement ID."
                ),
            )

        now = datetime.utcnow()

        contract.signature_provider = "adobe"
        contract.adobe_agreement_id = (
            agreement_id
        )
        contract.adobe_status = "IN_PROCESS"
        contract.adobe_sent_at = now
        contract.adobe_last_synced_at = now

        # Agreement creation is asynchronous.
        # Try once, but do not fail the send if Adobe
        # has not generated the signing URL yet.
        try:
            signing_url = (
                _adobe_get_signing_url(
                    api_base=api_base,
                    token=token,
                    agreement_id=agreement_id,
                    signer_email=fighter_email,
                )
            )
        except HTTPException:
            signing_url = ""

        if signing_url:
            contract.adobe_signing_url = (
                signing_url
            )

        db.commit()
        db.refresh(contract)

        return {
            "ok": True,
            "contract_id": contract.id,
            "signature_provider": "adobe",
            "agreement_id":
                contract.adobe_agreement_id,
            "status":
                contract.adobe_status,
            "signing_url":
                contract.adobe_signing_url
                or "",
            "message": (
                "Contract sent through Adobe Sign."
            ),
        }


    @router.get("/contracts/{contract_id}/adobe/status")
    def get_adobe_contract_status(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        import requests
        from datetime import datetime

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        agreement_id = str(
            getattr(
                contract,
                "adobe_agreement_id",
                "",
            )
            or ""
        ).strip()

        if not agreement_id:
            return {
                "contract_id": contract.id,
                "signature_provider":
                    contract.signature_provider
                    or "tng",
                "agreement_id": "",
                "status": "",
                "signing_url": "",
                "sent": False,
            }

        token = _adobe_sign_access_token()
        api_base = _adobe_sign_api_base(token)

        response = requests.get(
            (
                f"{api_base}"
                "/api/rest/v6/agreements/"
                f"{agreement_id}"
            ),
            headers=_adobe_sign_headers(token),
            timeout=10,
        )

        if not response.ok:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Could not retrieve Adobe "
                    "agreement status: "
                    + _adobe_sign_error(
                        response,
                        "Adobe agreement status failed.",
                    )
                ),
            )

        body = response.json()

        adobe_status = str(
            body.get("status") or ""
        ).strip()

        now = datetime.utcnow()

        if adobe_status:
            contract.adobe_status = adobe_status

        contract.adobe_last_synced_at = now

        if adobe_status.upper() == "SIGNED":
            contract.adobe_signed_at = (
                contract.adobe_signed_at
                or now
            )

        db.commit()
        db.refresh(contract)

        return {
            "contract_id": contract.id,
            "signature_provider": "adobe",
            "agreement_id":
                contract.adobe_agreement_id,
            "status":
                contract.adobe_status or "",
            "signing_url":
                contract.adobe_signing_url or "",
            "sent": True,
            "signed_at":
                contract.adobe_signed_at,
        }


    @router.post("/contracts/{contract_id}/adobe/sync")
    def sync_adobe_contract(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        import requests
        from datetime import datetime

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        agreement_id = str(
            getattr(
                contract,
                "adobe_agreement_id",
                "",
            )
            or ""
        ).strip()

        if not agreement_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This contract has not been sent "
                    "through Adobe Sign."
                ),
            )

        token = _adobe_sign_access_token()
        api_base = _adobe_sign_api_base(token)

        response = requests.get(
            (
                f"{api_base}/api/rest/v6/agreements/"
                f"{agreement_id}"
            ),
            headers=_adobe_sign_headers(token),
            timeout=10,
        )

        if not response.ok:
            raise HTTPException(
                status_code=502,
                detail=(
                    "Adobe agreement sync failed: "
                    + _adobe_sign_error(
                        response,
                        "Could not sync Adobe agreement.",
                    )
                ),
            )

        body = response.json()

        status = str(
            body.get("status") or ""
        ).strip().upper()

        contract.adobe_status = status
        contract.adobe_last_synced_at = (
            datetime.utcnow()
        )

        imported_pdf = False

        if status == "SIGNED":
            pdf_bytes = (
                _adobe_download_completed_pdf(
                    api_base=api_base,
                    token=token,
                    agreement_id=agreement_id,
                )
            )

            _store_adobe_signed_pdf(
                db=db,
                contract=contract,
                pdf_bytes=pdf_bytes,
            )

            imported_pdf = True

        db.commit()
        db.refresh(contract)

        return {
            "ok": True,
            "contract_id": contract.id,
            "agreement_id": agreement_id,
            "status": contract.adobe_status,
            "signed":
                contract.adobe_status == "SIGNED",
            "signed_pdf_imported":
                imported_pdf,
            "signed_at":
                contract.adobe_signed_at,
        }


    @router.get("/contracts/{contract_id}/adobe/signing-url")
    def get_adobe_contract_signing_url(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        from datetime import datetime

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        agreement_id = str(
            getattr(
                contract,
                "adobe_agreement_id",
                "",
            )
            or ""
        ).strip()

        if not agreement_id:
            raise HTTPException(
                status_code=400,
                detail=(
                    "This contract has not been "
                    "sent through Adobe Sign."
                ),
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id
                == contract.fighter_id
            )
            .first()
        )

        fighter_email = str(
            getattr(fighter, "email", "")
            or ""
        ).strip()

        token = _adobe_sign_access_token()
        api_base = _adobe_sign_api_base(token)

        signing_url = _adobe_get_signing_url(
            api_base=api_base,
            token=token,
            agreement_id=agreement_id,
            signer_email=fighter_email,
        )

        if not signing_url:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Adobe is still preparing the "
                    "agreement. Try again shortly."
                ),
            )

        contract.adobe_signing_url = (
            signing_url
        )
        contract.adobe_last_synced_at = (
            datetime.utcnow()
        )

        db.commit()

        return {
            "contract_id": contract.id,
            "agreement_id": agreement_id,
            "signing_url": signing_url,
        }


    @router.get("/adobe/webhook")
    def verify_adobe_webhook(
        request: Request,
    ):
        import json

        received_client_id = str(
            request.headers.get(
                "x-adobesign-clientid",
                "",
            )
            or ""
        ).strip()

        expected_client_id = str(
            os.getenv(
                "ADOBE_SIGN_CLIENT_ID",
                "",
            )
            or ""
        ).strip()

        if not expected_client_id:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Adobe webhook client ID "
                    "is not configured."
                ),
            )

        if (
            not received_client_id
            or received_client_id
            != expected_client_id
        ):
            raise HTTPException(
                status_code=403,
                detail="Invalid Adobe webhook client ID.",
            )

        return Response(
            content=json.dumps({
                "xAdobeSignClientId":
                    received_client_id,
            }),
            media_type="application/json",
            headers={
                "X-AdobeSign-ClientId":
                    received_client_id,
            },
        )


    @router.post("/adobe/webhook")
    async def receive_adobe_webhook(
        request: Request,
        db: Session = Depends(get_db),
    ):
        import json
        from datetime import datetime

        received_client_id = str(
            request.headers.get(
                "x-adobesign-clientid",
                "",
            )
            or ""
        ).strip()

        expected_client_id = str(
            os.getenv(
                "ADOBE_SIGN_CLIENT_ID",
                "",
            )
            or ""
        ).strip()

        if not expected_client_id:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Adobe webhook client ID "
                    "is not configured."
                ),
            )

        if (
            not received_client_id
            or received_client_id
            != expected_client_id
        ):
            raise HTTPException(
                status_code=403,
                detail="Invalid Adobe webhook client ID.",
            )

        raw_body = await request.body()

        try:
            payload = (
                json.loads(raw_body.decode("utf-8"))
                if raw_body
                else {}
            )
        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid Adobe webhook payload.",
            )

        agreement = (
            payload.get("agreement")
            or {}
        )

        agreement_id = str(
            agreement.get("id")
            or payload.get(
                "eventResourceParentId"
            )
            or ""
        ).strip()

        status = str(
            agreement.get("status")
            or ""
        ).strip().upper()

        # Adobe may send verification-like POSTs.
        # Echo the client ID even when there is
        # no agreement resource yet.
        if not agreement_id:
            return Response(
                content=json.dumps({
                    "xAdobeSignClientId":
                        received_client_id,
                }),
                media_type="application/json",
                headers={
                    "X-AdobeSign-ClientId":
                        received_client_id,
                },
            )

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.adobe_agreement_id
                == agreement_id
            )
            .first()
        )

        # Do not fail Adobe delivery just because
        # the agreement is unrelated to TNGOS.
        if not contract:
            return Response(
                content=json.dumps({
                    "xAdobeSignClientId":
                        received_client_id,
                }),
                media_type="application/json",
                headers={
                    "X-AdobeSign-ClientId":
                        received_client_id,
                },
            )

        contract.adobe_status = (
            status
            or contract.adobe_status
            or ""
        )

        contract.adobe_last_synced_at = (
            datetime.utcnow()
        )

        if status == "SIGNED":
            token = _adobe_sign_access_token()
            api_base = _adobe_sign_api_base(
                token
            )

            pdf_bytes = (
                _adobe_download_completed_pdf(
                    api_base=api_base,
                    token=token,
                    agreement_id=agreement_id,
                )
            )

            _store_adobe_signed_pdf(
                db=db,
                contract=contract,
                pdf_bytes=pdf_bytes,
            )

        elif status in (
            "CANCELLED",
            "ABORTED",
            "EXPIRED",
        ):
            contract.status = (
                status.lower()
            )

        db.commit()

        return Response(
            content=json.dumps({
                "xAdobeSignClientId":
                    received_client_id,
            }),
            media_type="application/json",
            headers={
                "X-AdobeSign-ClientId":
                    received_client_id,
            },
        )


    @router.post("/contracts/{contract_id}/send-email")
    def send_contract_email(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(BoxingContract.id == contract_id)
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == contract.fighter_id
            )
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        fighter_email = str(
            fighter.email or ""
        ).strip()

        if not fighter_email:
            raise HTTPException(
                status_code=400,
                detail="Fighter does not have an email address.",
            )

        resend_api_key = os.getenv("RESEND_API_KEY")

        if not email_configured():
            raise HTTPException(
                status_code=500,
                detail="Email is not configured. Connect Microsoft 365 in System Overview.",
            )

        resend.api_key = resend_api_key

        sender_email = os.getenv(
            "RESEND_FROM_EMAIL",
            "TNG Boxing <marketing@tngboxinggym.com>",
        )

        frontend_url = os.getenv(
            "FRONTEND_URL",
            "https://tngos.tngboxinggym.com",
        ).rstrip("/")

        portal_url = frontend_url

        subject = (
            f"TNG Boxing Contract - "
            f"{contract.event_name or 'Fight Agreement'}"
        )

        boxer_name = (
            contract.boxer_name
            or fighter.legal_name
            or "Fighter"
        )

        opponent_name = (
            contract.opponent_name
            or "Opponent TBD"
        )

        event_name = (
            contract.event_name
            or "TNG Boxing Event"
        )

        event_date = contract.event_date or ""

        send_email(
            {
                "from": sender_email,
                "to": [fighter_email],
                "subject": subject,
                "html": f"""
                <div style="
                    font-family:Arial,sans-serif;
                    max-width:620px;
                    margin:auto;
                    padding:24px;
                    color:#18181b;
                ">
                    <h2 style="margin-bottom:8px;">
                        TNG Boxing Fight Contract
                    </h2>

                    <p>
                        {boxer_name}, your fight contract
                        is ready for review.
                    </p>

                    <div style="
                        border:1px solid #ddd;
                        border-radius:10px;
                        padding:16px;
                        margin:20px 0;
                    ">
                        <p>
                            <strong>Event:</strong>
                            {event_name}
                        </p>

                        <p>
                            <strong>Date:</strong>
                            {event_date}
                        </p>

                        <p>
                            <strong>Opponent:</strong>
                            {opponent_name}
                        </p>

                        <p>
                            <strong>Weight:</strong>
                            {contract.maximum_weight or ""}
                            lbs
                        </p>

                        <p>
                            <strong>Gross Purse:</strong>
                            ${float(contract.gross_purse or 0):,.2f}
                        </p>
                    </div>

                    <p>
                        Log in to your TNGOS Fighter Portal
                        to review the agreement and respond.
                    </p>

                    <p style="margin:30px 0;">
                        <a
                            href="{portal_url}"
                            style="
                                background:#111;
                                color:#fff;
                                padding:12px 20px;
                                text-decoration:none;
                                border-radius:6px;
                                font-weight:bold;
                            "
                        >
                            Open Fighter Portal
                        </a>
                    </p>

                    <p>
                        You will also be able to download,
                        sign, or upload your signed contract
                        from the portal as those contract
                        options are enabled.
                    </p>

                    <p style="margin-top:30px;">
                        <strong>
                            TNG Boxing - Earned Not Given
                        </strong>
                    </p>
                </div>
                """,
            }
        )

        return {
            "ok": True,
            "contract_id": contract.id,
            "fighter_id": fighter.id,
            "email": fighter_email,
            "message": (
                f"Contract email sent to {fighter_email}."
            ),
        }


    @router.get("/contracts/{contract_id}/signed-status")
    def signed_contract_status(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        signature = (
            db.query(BoxingContractSignature)
            .filter(
                BoxingContractSignature.contract_id
                == contract.id
            )
            .first()
        )

        document = (
            db.query(BoxingSignedContractDocument)
            .filter(
                BoxingSignedContractDocument.contract_id
                == contract.id
            )
            .first()
        )

        if not document:
            return {
                "contract_id": contract.id,
            "electronically_signed":
                signature is not None,
            "electronic_signature": (
                {
                    "typed_legal_name":
                        signature.typed_legal_name,
                    "signed_at":
                        signature.signed_at,
                    "snapshot_sha256":
                        signature.snapshot_sha256,
                    "template_version":
                        signature.template_version,
                    "signer_user_id":
                        signature.signer_user_id,
                }
                if signature
                else None
            ),
                "signed_document": False,
                "status": "not_uploaded",
            }

        return {
            "contract_id": contract.id,
            "electronically_signed":
                signature is not None,
            "electronic_signature": (
                {
                    "typed_legal_name":
                        signature.typed_legal_name,
                    "signed_at":
                        signature.signed_at,
                    "snapshot_sha256":
                        signature.snapshot_sha256,
                    "template_version":
                        signature.template_version,
                    "signer_user_id":
                        signature.signer_user_id,
                }
                if signature
                else None
            ),
            "signed_document": True,
            "status": "signed_document_uploaded",
            "document_id": document.id,
            "file_name": document.file_name,
            "file_size": document.file_size,
            "content_type": document.content_type,
            "source": document.source,
            "uploaded_by_name":
                document.uploaded_by_name,
            "uploaded_at": document.uploaded_at,
        }


    @router.post("/contracts/{contract_id}/signed-upload")
    async def upload_signed_contract(
        contract_id: int,
        file: UploadFile = File(...),
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        file_name = str(
            file.filename or "signed-contract.pdf"
        ).strip()

        if not file_name.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Signed contract must be a PDF."
                ),
            )

        contents = await file.read()

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="Uploaded PDF is empty.",
            )

        max_size = 10 * 1024 * 1024

        if len(contents) > max_size:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Signed contract PDF must be "
                    "10 MB or smaller."
                ),
            )

        # Verify the file actually begins like a PDF,
        # rather than trusting only the filename.
        if not contents.startswith(b"%PDF"):
            raise HTTPException(
                status_code=400,
                detail=(
                    "The uploaded file is not a valid PDF."
                ),
            )

        document = (
            db.query(BoxingSignedContractDocument)
            .filter(
                BoxingSignedContractDocument.contract_id
                == contract.id
            )
            .first()
        )

        if not document:
            document = BoxingSignedContractDocument(
                contract_id=contract.id,
            )
            db.add(document)

        document.file_name = file_name
        document.content_type = "application/pdf"
        document.file_size = len(contents)
        document.file_data = contents
        document.source = "staff_upload"

        document.uploaded_by_user_id = getattr(
            user,
            "id",
            None,
        )

        document.uploaded_by_name = str(
            getattr(user, "name", "")
            or getattr(user, "email", "")
            or ""
        )

        document.uploaded_at = datetime.utcnow()
        document.updated_at = datetime.utcnow()

        db.commit()
        db.refresh(document)

        return {
            "ok": True,
            "contract_id": contract.id,
            "document_id": document.id,
            "status": "signed_document_uploaded",
            "file_name": document.file_name,
            "file_size": document.file_size,
            "uploaded_by_name":
                document.uploaded_by_name,
            "uploaded_at": document.uploaded_at,
            "message": (
                "Signed contract uploaded securely."
            ),
        }


    @router.get("/contracts/{contract_id}/signed-file")
    def download_signed_contract(
        contract_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(
                BoxingContract.id == contract_id
            )
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        from app.matchmaker.signed_download import signed_contract_response
        return signed_contract_response(db, contract)


    @router.patch("/contracts/{contract_id}")
    def update_contract(
        contract_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        contract = (
            db.query(BoxingContract)
            .filter(BoxingContract.id == contract_id)
            .first()
        )

        if not contract:
            raise HTTPException(
                status_code=404,
                detail="Contract not found",
            )

        signature = (
            db.query(BoxingContractSignature)
            .filter(
                BoxingContractSignature.contract_id
                == contract.id
            )
            .first()
        )

        if signature:
            raise HTTPException(
                status_code=409,
                detail=(
                    "This contract has been electronically "
                    "signed and its terms are locked. "
                    "Create a new contract revision before "
                    "changing material terms."
                ),
            )

        allowed = {
            "contract_date",
            "promoter_name",
            "promoter_address",
            "promoter_phone",
            "promoter_matchmaker",
            "gross_purse",
            "travel_expense",
            "deductions",
            "additional_terms",
            "cancellation_pay",
            "status",
        }

        money_fields = {
            "gross_purse",
            "travel_expense",
            "deductions",
            "cancellation_pay",
        }

        from .deductions import ContractDeductions
        if "deductions" in data and db.get(ContractDeductions, contract.id):
            raise HTTPException(409, "Use the itemized deductions editor for this contract.")

        for key, value in data.items():
            if key not in allowed:
                continue

            if key in money_fields:
                setattr(
                    contract,
                    key,
                    float(value or 0),
                )
            else:
                setattr(
                    contract,
                    key,
                    str(value or "").strip(),
                )

        contract.boxer_paid = (
            (contract.gross_purse or 0)
            + (contract.travel_expense or 0)
            + (contract.per_diem_total or 0)
            - (contract.deductions or 0)
        )

        db.commit()
        db.refresh(contract)

        return {
            "id": contract.id,
            "status": contract.status,
            "gross_purse": contract.gross_purse,
            "ticket_commission_percent":
                getattr(
                    contract,
                    "ticket_commission_percent",
                    0,
                )
                or 0,
            "travel_expense": contract.travel_expense,
            "deductions": contract.deductions,
            "boxer_paid": contract.boxer_paid,
        }


    @router.patch("/bouts/{bout_id}/cancel")
    def cancel_bout(
        bout_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        reason = str(
            data.get("notes")
            or data.get("reason")
            or ""
        ).strip()

        if not reason:
            raise HTTPException(
                status_code=400,
                detail="Cancellation notes are required",
            )

        bout = (
            db.query(BoxingBout)
            .filter(BoxingBout.id == bout_id)
            .first()
        )

        if not bout:
            raise HTTPException(
                status_code=404,
                detail="Bout not found",
            )

        previous_notes = (bout.notes or "").strip()

        cancellation_note = (
            "BOUT CANCELLED / REMOVED\n"
            f"Reason: {reason}"
        )

        bout.notes = (
            f"{previous_notes}\n\n{cancellation_note}"
            if previous_notes
            else cancellation_note
        )

        bout.status = "cancelled"

        db.commit()
        db.refresh(bout)

        return {
            "id": bout.id,
            "event_id": bout.event_id,
            "status": bout.status,
            "notes": bout.notes,
        }


    @router.patch("/bouts/{bout_id}/purse")
    def update_bout_purse(
        bout_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        bout = (
            db.query(BoxingBout)
            .filter(BoxingBout.id == bout_id)
            .first()
        )

        if not bout:
            raise HTTPException(
                status_code=404,
                detail="Bout not found",
            )

        for field in ("red_purse", "blue_purse"):
            if field not in data:
                continue

            value = data.get(field)

            if value in ("", None):
                amount = 0.0
            else:
                try:
                    amount = float(value)
                except (TypeError, ValueError):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid {field}",
                    )

            if amount < 0:
                raise HTTPException(
                    status_code=400,
                    detail="Purse cannot be negative",
                )

            setattr(bout, field, amount)

        db.commit()
        db.refresh(bout)

        return {
            "id": bout.id,
            "red_purse": bout.red_purse or 0,
            "blue_purse": bout.blue_purse or 0,
            "total_purse": (
                (bout.red_purse or 0)
                + (bout.blue_purse or 0)
            ),
        }


    @router.patch("/bouts/{bout_id}/order")
    def update_bout_order(
        bout_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        bout = (
            db.query(BoxingBout)
            .filter(BoxingBout.id == bout_id)
            .first()
        )

        if not bout:
            raise HTTPException(
                status_code=404,
                detail="Bout not found",
            )

        try:
            order = int(data.get("bout_order"))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="Bout order must be a number",
            )

        if order < 1:
            raise HTTPException(
                status_code=400,
                detail="Bout order must be 1 or higher",
            )

        bout.bout_order = order
        db.commit()
        db.refresh(bout)

        return {
            "id": bout.id,
            "bout_order": bout.bout_order,
        }


    @router.post("/bouts")
    def create_bout(data: BoutCreate, db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        require_staff(user)

        if data.red_fighter_id == data.blue_fighter_id:
            raise HTTPException(status_code=400, detail="Pick two different fighters")

        if data.event_id:
            event_row=db.query(BoxingEvent).filter_by(id=data.event_id).with_for_update().first()
            if not event_row:raise HTTPException(404,'Event not found')
            fighters=db.query(BoxingFighter).filter(BoxingFighter.id.in_([data.red_fighter_id,data.blue_fighter_id])).order_by(BoxingFighter.id).with_for_update().all()
            if len(fighters)!=2:raise HTTPException(404,'One of the selected fighters no longer exists')
            conflict = db.query(BoxingBout).filter(
                BoxingBout.event_id == data.event_id,
                BoxingBout.status.notin_(["void", "cancelled"]),
                or_(
                    BoxingBout.red_fighter_id.in_([data.red_fighter_id, data.blue_fighter_id]),
                    BoxingBout.blue_fighter_id.in_([data.red_fighter_id, data.blue_fighter_id]),
                ),
            ).first()
            if conflict:
                raise HTTPException(status_code=400, detail="One fighter is already booked on this event")

        row = BoxingBout(**data.model_dump(), status="draft")
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"id": row.id, "status": row.status}




    # ============================================================
    # 2027 AUTO-MATCH ENGINE
    # ============================================================

    def auto_match_record(record_value):
        import re
        raw = str(record_value or "").strip()

        match = re.search(
            r"(\d+)\s*-\s*(\d+)(?:\s*-\s*(\d+))?",
            raw,
        )

        if not match:
            return 0, 0, 0

        return (
            int(match.group(1) or 0),
            int(match.group(2) or 0),
            int(match.group(3) or 0),
        )


    def auto_match_availability(
        db,
        fighter_id,
        event_id,
    ):
        row = (
            db.query(BoxingFighterAvailability)
            .filter(
                BoxingFighterAvailability.fighter_id == fighter_id,
                BoxingFighterAvailability.event_id == event_id,
            )
            .order_by(BoxingFighterAvailability.id.desc())
            .first()
        )

        if row:
            return row

        return (
            db.query(BoxingFighterAvailability)
            .filter(
                BoxingFighterAvailability.fighter_id == fighter_id,
                BoxingFighterAvailability.event_id.is_(None),
            )
            .order_by(BoxingFighterAvailability.id.desc())
            .first()
        )


    def auto_match_float(value):
        try:
            if value in (None, ""):
                return None
            return float(value)
        except (TypeError, ValueError):
            return None


    def auto_match_weight(fighter, availability):
        fight_weight = auto_match_float(
            getattr(fighter, "fight_weight", None)
        )

        minimum = auto_match_float(
            availability.weight_min
            if availability
            else getattr(
                fighter,
                "available_weight_min",
                None,
            )
        )

        maximum = auto_match_float(
            availability.weight_max
            if availability
            else getattr(
                fighter,
                "available_weight_max",
                None,
            )
        )

        has_explicit_range = (
            minimum is not None
            or maximum is not None
        )

        preferred = auto_match_float(
            availability.preferred_weight
            if availability
            else None
        )

        if preferred is None:
            preferred = fight_weight

        if preferred is None and minimum is not None and maximum is not None:
            preferred = (minimum + maximum) / 2

        if preferred is None:
            return None

        if minimum is None:
            minimum = preferred

        if maximum is None:
            maximum = preferred

        return {
            "preferred": preferred,
            "min": minimum,
            "max": maximum,
            "has_explicit_range": has_explicit_range,
        }


    def auto_match_previous_pair(
        db,
        first_id,
        second_id,
    ):
        return (
            db.query(BoxingBout)
            .filter(
                or_(
                    (
                        (BoxingBout.red_fighter_id == first_id)
                        &
                        (BoxingBout.blue_fighter_id == second_id)
                    ),
                    (
                        (BoxingBout.red_fighter_id == second_id)
                        &
                        (BoxingBout.blue_fighter_id == first_id)
                    ),
                )
            )
            .first()
            is not None
        )


    def auto_match_score(
        fighter_a,
        fighter_b,
        weight_a,
        weight_b,
        same_city,
        same_state,
        rematch,
    ):
        weight_diff = abs(
            weight_a["preferred"] -
            weight_b["preferred"]
        )

        aw, al, ad = auto_match_record(
            getattr(fighter_a, "pro_record", "")
        )

        bw, bl, bd = auto_match_record(
            getattr(fighter_b, "pro_record", "")
        )

        a_total = aw + al + ad
        b_total = bw + bl + bd

        score = 100.0

        score -= min(weight_diff * 5, 40)
        score -= min(abs(a_total - b_total) * 3, 24)
        score -= min(abs(aw - bw) * 1.5, 12)
        score -= min(abs(al - bl), 8)

        if same_city:
            score += 5
        elif same_state:
            score += 2

        if rematch:
            score -= 20

        return max(
            0,
            min(100, round(score, 1)),
        )


    @router.post("/events/{event_id}/auto-match-proposals")
    def auto_match_proposals(
        event_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_matchmaker_access(user)

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == event_id)
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        try:
            desired_bouts = int(
                data.get("desired_bouts") or 6
            )
        except (TypeError, ValueError):
            desired_bouts = 6

        desired_bouts = max(
            1,
            min(desired_bouts, 20),
        )

        try:
            max_gap = float(
                data.get(
                    "max_weight_difference",
                    8,
                )
            )
        except (TypeError, ValueError):
            max_gap = 8

        allow_rematches = bool(
            data.get(
                "allow_rematches",
                False,
            )
        )

        include_male = bool(
            data.get(
                "include_male",
                True,
            )
        )

        include_female = bool(
            data.get(
                "include_female",
                True,
            )
        )

        if not include_male and not include_female:
            raise HTTPException(
                status_code=400,
                detail="Select Male, Female, or both for Auto-Match",
            )

        existing_bouts = (
            db.query(BoxingBout)
            .filter(
                BoxingBout.event_id == event.id
            )
            .all()
        )

        booked = set()

        for bout in existing_bouts:
            if bout.red_fighter_id:
                booked.add(
                    bout.red_fighter_id
                )
            if bout.blue_fighter_id:
                booked.add(
                    bout.blue_fighter_id
                )

        pool = []
        exclusions = []

        fighters = (
            db.query(BoxingFighter)
            .order_by(BoxingFighter.id.asc())
            .all()
        )

        for fighter in fighters:
            if fighter.id in booked:
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Already booked on this event",
                })
                continue

            fighter_sex = str(
                getattr(
                    fighter,
                    "sex",
                    "",
                )
                or ""
            ).strip().lower()

            # Auto-Match requires a known sex classification.
            # Never automatically pair male and female fighters.
            if fighter_sex not in {"male", "female"}:
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Missing Male/Female selection",
                })
                continue

            if fighter_sex == "male" and not include_male:
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Male pool turned off",
                })
                continue

            if fighter_sex == "female" and not include_female:
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Female pool turned off",
                })
                continue

            if not bool(
                getattr(
                    fighter,
                    "available",
                    True,
                )
            ):
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Fighter marked unavailable",
                })
                continue

            availability = auto_match_availability(
                db,
                fighter.id,
                event.id,
            )

            if (
                availability
                and not bool(
                    availability.available
                )
            ):
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Manager/event availability says unavailable",
                })
                continue

            weight = auto_match_weight(
                fighter,
                availability,
            )

            if not weight:
                exclusions.append({
                    "fighter_id": fighter.id,
                    "fighter_name": fighter.legal_name,
                    "reason": "Missing fight weight",
                })
                continue

            pool.append({
                "fighter": fighter,
                "weight": weight,
            })

        candidates = []

        for i, left in enumerate(pool):
            for right in pool[i + 1:]:
                fighter_a = left["fighter"]
                fighter_b = right["fighter"]

                sex_a = str(
                    getattr(fighter_a, "sex", "") or ""
                ).strip().lower()

                sex_b = str(
                    getattr(fighter_b, "sex", "") or ""
                ).strip().lower()

                # Hard safety rule: Auto-Match never creates
                # a mixed-sex proposed boxing bout.
                if (
                    sex_a not in {"male", "female"}
                    or sex_b not in {"male", "female"}
                    or sex_a != sex_b
                ):
                    continue

                wa = left["weight"]
                wb = right["weight"]

                gap = abs(
                    wa["preferred"] -
                    wb["preferred"]
                )

                if gap > max_gap:
                    continue

                # If both fighters only have a normal fight weight,
                # the Max Weight Gap controls compatibility.
                #
                # Explicit manager/fighter min-max ranges are still
                # respected when they have actually been entered.
                if (
                    wa.get("has_explicit_range")
                    and wb.get("has_explicit_range")
                ):
                    overlaps = not (
                        wa["max"] < wb["min"]
                        or
                        wb["max"] < wa["min"]
                    )
                    if not overlaps:
                        continue

                elif wa.get("has_explicit_range"):
                    if not (
                        wa["min"]
                        <= wb["preferred"]
                        <= wa["max"]
                    ):
                        continue

                elif wb.get("has_explicit_range"):
                    if not (
                        wb["min"]
                        <= wa["preferred"]
                        <= wb["max"]
                    ):
                        continue

                rematch = auto_match_previous_pair(
                    db,
                    fighter_a.id,
                    fighter_b.id,
                )

                if (
                    rematch
                    and not allow_rematches
                ):
                    continue

                city_a = str(
                    getattr(
                        fighter_a,
                        "city",
                        "",
                    )
                    or ""
                ).lower()

                city_b = str(
                    getattr(
                        fighter_b,
                        "city",
                        "",
                    )
                    or ""
                ).lower()

                state_a = str(
                    getattr(
                        fighter_a,
                        "state",
                        "",
                    )
                    or ""
                ).lower()

                state_b = str(
                    getattr(
                        fighter_b,
                        "state",
                        "",
                    )
                    or ""
                ).lower()

                same_city = bool(
                    city_a
                    and city_b
                    and city_a == city_b
                )

                same_state = bool(
                    state_a
                    and state_b
                    and state_a == state_b
                )

                score = auto_match_score(
                    fighter_a,
                    fighter_b,
                    wa,
                    wb,
                    same_city,
                    same_state,
                    rematch,
                )

                candidates.append({
                    "fighter_a": fighter_a,
                    "fighter_b": fighter_b,
                    "weight_a": wa,
                    "weight_b": wb,
                    "gap": round(gap, 1),
                    "score": score,
                    "rematch": rematch,
                    "same_city": same_city,
                    "proposed_weight": round(
                        (
                            wa["preferred"]
                            + wb["preferred"]
                        ) / 2,
                        1,
                    ),
                })

        candidates.sort(
            key=lambda row: (
                -row["score"],
                row["gap"],
            )
        )

        used = set()
        proposals = []

        for candidate in candidates:
            if len(proposals) >= desired_bouts:
                break

            a = candidate["fighter_a"]
            b = candidate["fighter_b"]

            if (
                a.id in used
                or b.id in used
            ):
                continue

            used.add(a.id)
            used.add(b.id)

            proposals.append({
                "proposal_number": len(proposals) + 1,
                "red_fighter_id": a.id,
                "blue_fighter_id": b.id,
                "red_fighter": fighter_dict(a),
                "blue_fighter": fighter_dict(b),
                "red_weight": candidate["weight_a"],
                "blue_weight": candidate["weight_b"],
                "proposed_weight": candidate["proposed_weight"],
                "weight_difference": candidate["gap"],
                "match_score": candidate["score"],
                "previous_opponents": candidate["rematch"],
                "same_city": candidate["same_city"],
                "recommended_rounds": 4,
                "bout_type": "pro",
            })

        return {
            "event": {
                "id": event.id,
                "name": event.name,
                "event_date": event.event_date,
            },
            "eligible_fighters": len(pool),
            "candidate_pairs": len(candidates),
            "proposals": proposals,
            "exclusions": exclusions,
            "diagnostics": {
                "total_fighters": len(fighters),
                "eligible_fighters": len(pool),
                "candidate_pairs": len(candidates),
                "proposed_bouts": len(proposals),
                "excluded_fighters": len(exclusions),
            },
        }


    # ============================================================
    # MANAGER ADMINISTRATION
    # ============================================================

    def manager_admin_dict(db: Session, manager):
        account = (
            db.query(User)
            .filter(User.id == manager.user_id)
            .first()
        )

        assignments = (
            db.query(BoxingManagerFighter)
            .filter(
                BoxingManagerFighter.manager_account_id
                == manager.id
            )
            .order_by(
                BoxingManagerFighter.active.desc(),
                BoxingManagerFighter.id.desc(),
            )
            .all()
        )

        active_fighters = []
        history = []

        for assignment in assignments:
            fighter = assignment.fighter

            item = {
                "assignment_id": assignment.id,
                "fighter_id": assignment.fighter_id,
                "fighter": (
                    fighter_dict(fighter)
                    if fighter
                    else None
                ),
                "active": bool(assignment.active),
                "assigned_at": (
                    assignment.assigned_at.isoformat()
                    if assignment.assigned_at
                    else None
                ),
                "released_at": (
                    assignment.released_at.isoformat()
                    if assignment.released_at
                    else None
                ),
                "notes": assignment.notes or "",
            }

            history.append(item)

            if assignment.active:
                active_fighters.append(item)

        return {
            "id": manager.id,
            "user_id": manager.user_id,
            "user_name": (
                account.name
                if account
                else ""
            ),
            "user_email": (
                account.email
                if account
                else ""
            ),
            "user_active": (
                bool(account.active)
                if account
                else False
            ),
            "user_role": (
                account.role
                if account
                else ""
            ),
            "display_name": manager.display_name or "",
            "company_name": manager.company_name or "",
            "phone": manager.phone or "",
            "email": manager.email or "",
            "license_number": manager.license_number or "",
            "license_state": manager.license_state or "",
            "active": bool(manager.active),
            "notes": manager.notes or "",
            "active_fighters": active_fighters,
            "assignment_history": history,
            "created_at": (
                manager.created_at.isoformat()
                if manager.created_at
                else None
            ),
            "updated_at": (
                manager.updated_at.isoformat()
                if manager.updated_at
                else None
            ),
        }


    @router.get("/manager-admin")
    def list_manager_accounts_admin(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        rows = (
            db.query(BoxingManagerAccount)
            .order_by(
                BoxingManagerAccount.display_name.asc(),
                BoxingManagerAccount.id.asc(),
            )
            .all()
        )

        return [
            manager_admin_dict(db, row)
            for row in rows
        ]


    @router.get("/manager-admin/eligible-users")
    def list_manager_users_admin(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        users = (
            db.query(User)
            .filter(User.role == "manager")
            .order_by(User.name.asc(), User.id.asc())
            .all()
        )

        results = []

        for account in users:
            manager = (
                db.query(BoxingManagerAccount)
                .filter(
                    BoxingManagerAccount.user_id
                    == account.id
                )
                .first()
            )

            results.append({
                "id": account.id,
                "name": account.name or "",
                "email": account.email or "",
                "active": bool(account.active),
                "manager_account_id": (
                    manager.id
                    if manager
                    else None
                ),
                "manager_profile_exists": bool(manager),
            })

        return results


    @router.post("/manager-admin")
    def create_or_update_manager_account_admin(
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        try:
            user_id = int(data.get("user_id"))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail="user_id is required",
            )

        account = (
            db.query(User)
            .filter(User.id == user_id)
            .first()
        )

        if not account:
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        if account.role != "manager":
            raise HTTPException(
                status_code=400,
                detail=(
                    "User role must be manager before "
                    "creating a manager profile"
                ),
            )

        manager = (
            db.query(BoxingManagerAccount)
            .filter(
                BoxingManagerAccount.user_id
                == account.id
            )
            .first()
        )

        created = False

        if not manager:
            manager = BoxingManagerAccount(
                user_id=account.id,
                display_name=account.name or "",
                email=account.email or "",
                active=True,
            )
            db.add(manager)
            db.flush()
            created = True

        if "display_name" in data:
            manager.display_name = str(
                data.get("display_name") or ""
            ).strip()

        if "company_name" in data:
            manager.company_name = str(
                data.get("company_name") or ""
            ).strip()

        if "phone" in data:
            manager.phone = str(
                data.get("phone") or ""
            ).strip()

        if "email" in data:
            manager.email = str(
                data.get("email") or ""
            ).strip()

        if "license_number" in data:
            manager.license_number = str(
                data.get("license_number") or ""
            ).strip()

        if "license_state" in data:
            manager.license_state = str(
                data.get("license_state") or ""
            ).strip()

        if "notes" in data:
            manager.notes = str(
                data.get("notes") or ""
            ).strip()

        if "active" in data:
            manager.active = bool(data.get("active"))

        if not manager.display_name:
            manager.display_name = account.name or ""

        if not manager.email:
            manager.email = account.email or ""

        db.commit()
        db.refresh(manager)

        result = manager_admin_dict(db, manager)
        result["created"] = created
        result["message"] = (
            "Manager profile created"
            if created
            else "Manager profile updated"
        )

        return result


    @router.post(
        "/manager-admin/{manager_id}/fighters/{fighter_id}"
    )
    def assign_manager_fighter_admin(
        manager_id: int,
        fighter_id: int,
        data: dict = None,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        data = data or {}

        manager = (
            db.query(BoxingManagerAccount)
            .filter(
                BoxingManagerAccount.id == manager_id
            )
            .first()
        )

        if not manager:
            raise HTTPException(
                status_code=404,
                detail="Manager profile not found",
            )

        if not manager.active:
            raise HTTPException(
                status_code=400,
                detail="Manager profile is inactive",
            )

        account = (
            db.query(User)
            .filter(User.id == manager.user_id)
            .first()
        )

        if not account or account.role != "manager":
            raise HTTPException(
                status_code=400,
                detail="Linked user is not a manager",
            )

        if not account.active:
            raise HTTPException(
                status_code=400,
                detail="Manager user account is inactive",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .with_for_update()
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        current = (
            db.query(BoxingManagerFighter)
            .filter(
                BoxingManagerFighter.fighter_id
                == fighter.id,
                BoxingManagerFighter.active.is_(True),
            )
            .all()
        )

        for assignment in current:
            if (
                assignment.manager_account_id
                == manager.id
            ):
                return {
                    "assignment_id": assignment.id,
                    "manager_account_id": manager.id,
                    "fighter_id": fighter.id,
                    "active": True,
                    "message": (
                        "Fighter is already assigned "
                        "to this manager"
                    ),
                }

        now = datetime.utcnow()

        # A fighter has one active manager at a time.
        # Preserve older records as assignment history.
        for assignment in current:
            assignment.active = False
            assignment.released_at = now

        assignment = BoxingManagerFighter(
            manager_account_id=manager.id,
            fighter_id=fighter.id,
            active=True,
            assigned_at=now,
            released_at=None,
            notes=str(
                data.get("notes") or ""
            ).strip(),
        )

        db.add(assignment)
        db.commit()
        db.refresh(assignment)

        return {
            "assignment_id": assignment.id,
            "manager_account_id": manager.id,
            "fighter_id": fighter.id,
            "active": True,
            "assigned_at": (
                assignment.assigned_at.isoformat()
                if assignment.assigned_at
                else None
            ),
            "message": "Fighter assigned to manager",
        }


    @router.delete(
        "/manager-admin/{manager_id}/fighters/{fighter_id}"
    )
    def release_manager_fighter_admin(
        manager_id: int,
        fighter_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        manager = (
            db.query(BoxingManagerAccount)
            .filter(
                BoxingManagerAccount.id == manager_id
            )
            .first()
        )

        if not manager:
            raise HTTPException(
                status_code=404,
                detail="Manager profile not found",
            )

        assignment = (
            db.query(BoxingManagerFighter)
            .filter(
                BoxingManagerFighter.manager_account_id
                == manager.id,
                BoxingManagerFighter.fighter_id
                == fighter_id,
                BoxingManagerFighter.active.is_(True),
            )
            .first()
        )

        if not assignment:
            raise HTTPException(
                status_code=404,
                detail="Active manager assignment not found",
            )

        assignment.active = False
        assignment.released_at = datetime.utcnow()

        db.commit()
        db.refresh(assignment)

        return {
            "assignment_id": assignment.id,
            "manager_account_id": manager.id,
            "fighter_id": fighter_id,
            "active": False,
            "released_at": (
                assignment.released_at.isoformat()
                if assignment.released_at
                else None
            ),
            "message": "Fighter released from manager",
        }


    @router.get(
        "/manager-admin/{manager_id}/assignments"
    )
    def manager_assignment_history_admin(
        manager_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_admin(user)

        manager = (
            db.query(BoxingManagerAccount)
            .filter(
                BoxingManagerAccount.id == manager_id
            )
            .first()
        )

        if not manager:
            raise HTTPException(
                status_code=404,
                detail="Manager profile not found",
            )

        assignments = (
            db.query(BoxingManagerFighter)
            .filter(
                BoxingManagerFighter.manager_account_id
                == manager.id
            )
            .order_by(
                BoxingManagerFighter.id.desc()
            )
            .all()
        )

        return [
            {
                "assignment_id": assignment.id,
                "manager_account_id": manager.id,
                "fighter_id": assignment.fighter_id,
                "fighter": (
                    fighter_dict(assignment.fighter)
                    if assignment.fighter
                    else None
                ),
                "active": bool(assignment.active),
                "assigned_at": (
                    assignment.assigned_at.isoformat()
                    if assignment.assigned_at
                    else None
                ),
                "released_at": (
                    assignment.released_at.isoformat()
                    if assignment.released_at
                    else None
                ),
                "notes": assignment.notes or "",
            }
            for assignment in assignments
        ]


    # ============================================================
    # MANAGER PORTAL
    # ============================================================

    def manager_account_for_user(
        db: Session,
        user,
        create_if_missing: bool = False,
    ):
        require_manager_access(user)

        # These /manager/me routes are intentionally self-scoped.
        if getattr(user, "role", None) != "manager":
            raise HTTPException(
                status_code=403,
                detail="Manager account required",
            )

        account = (
            db.query(BoxingManagerAccount)
            .filter(BoxingManagerAccount.user_id == user.id)
            .first()
        )

        if not account and create_if_missing:
            account = BoxingManagerAccount(
                user_id=user.id,
                display_name=user.name or "",
                email=user.email or "",
                active=True,
            )
            db.add(account)
            db.commit()
            db.refresh(account)

        if not account:
            raise HTTPException(
                status_code=404,
                detail="Manager profile not found",
            )

        if not account.active:
            raise HTTPException(
                status_code=403,
                detail="Manager profile is inactive",
            )

        return account


    def manager_owns_fighter(
        db: Session,
        manager_account_id: int,
        fighter_id: int,
    ):
        assignment = (
            db.query(BoxingManagerFighter)
            .filter(
                BoxingManagerFighter.manager_account_id
                == manager_account_id,
                BoxingManagerFighter.fighter_id == fighter_id,
                BoxingManagerFighter.active.is_(True),
            )
            .first()
        )

        if not assignment:
            raise HTTPException(
                status_code=403,
                detail="Fighter is not assigned to this manager",
            )

        return assignment


    @router.get("/manager/me")
    def manager_portal_profile(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        return {
            "id": manager.id,
            "user_id": manager.user_id,
            "display_name": manager.display_name or "",
            "company_name": manager.company_name or "",
            "phone": manager.phone or "",
            "email": manager.email or "",
            "license_number": manager.license_number or "",
            "license_state": manager.license_state or "",
            "active": bool(manager.active),
        }


    @router.get("/manager/me/fighters")
    def manager_portal_fighters(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        assignments = (
            db.query(BoxingManagerFighter)
            .filter(
                BoxingManagerFighter.manager_account_id == manager.id,
                BoxingManagerFighter.active.is_(True),
            )
            .order_by(BoxingManagerFighter.id.asc())
            .all()
        )

        results = []

        for assignment in assignments:
            fighter = assignment.fighter

            if not fighter:
                continue

            results.append({
                "assignment_id": assignment.id,
                "fighter": fighter_dict(fighter),
                "assigned_at": (
                    assignment.assigned_at.isoformat()
                    if assignment.assigned_at
                    else None
                ),
            })

        return results


    @router.get("/manager/me/availability")
    def manager_portal_availability(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        fighter_ids = [
            row[0]
            for row in (
                db.query(BoxingManagerFighter.fighter_id)
                .filter(
                    BoxingManagerFighter.manager_account_id
                    == manager.id,
                    BoxingManagerFighter.active.is_(True),
                )
                .all()
            )
        ]

        if not fighter_ids:
            return []

        rows = (
            db.query(BoxingFighterAvailability)
            .filter(
                BoxingFighterAvailability.fighter_id.in_(
                    fighter_ids
                )
            )
            .order_by(
                BoxingFighterAvailability.id.desc()
            )
            .all()
        )

        return [
            {
                "id": row.id,
                "fighter_id": row.fighter_id,
                "event_id": row.event_id,
                "available": bool(row.available),
                "start_date": row.start_date or "",
                "end_date": row.end_date or "",
                "weight_min": row.weight_min,
                "weight_max": row.weight_max,
                "preferred_weight": row.preferred_weight,
                "location": row.location or "",
                "travel_available": bool(
                    row.travel_available
                ),
                "notes": row.notes or "",
                "created_at": (
                    row.created_at.isoformat()
                    if row.created_at
                    else None
                ),
            }
            for row in rows
        ]


    @router.post(
        "/manager/me/fighters/{fighter_id}/availability"
    )
    def manager_set_fighter_availability(
        fighter_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        manager_owns_fighter(
            db,
            manager.id,
            fighter_id,
        )

        event_id = data.get("event_id")

        if event_id not in (None, ""):
            try:
                event_id = int(event_id)
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid event_id",
                )

            event = (
                db.query(BoxingEvent)
                .filter(BoxingEvent.id == event_id)
                .first()
            )

            if not event:
                raise HTTPException(
                    status_code=404,
                    detail="Event not found",
                )
        else:
            event_id = None

        def optional_float(name):
            value = data.get(name)

            if value in (None, ""):
                return None

            try:
                return float(value)
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid {name}",
                )

        row = BoxingFighterAvailability(
            fighter_id=fighter_id,
            event_id=event_id,
            available=bool(
                data.get("available", True)
            ),
            start_date=str(
                data.get("start_date") or ""
            ).strip(),
            end_date=str(
                data.get("end_date") or ""
            ).strip(),
            weight_min=optional_float("weight_min"),
            weight_max=optional_float("weight_max"),
            preferred_weight=optional_float(
                "preferred_weight"
            ),
            location=str(
                data.get("location") or ""
            ).strip(),
            travel_available=bool(
                data.get("travel_available", True)
            ),
            notes=str(
                data.get("notes") or ""
            ).strip(),
            created_by_user_id=user.id,
        )

        if (
            row.weight_min is not None
            and row.weight_max is not None
            and row.weight_min > row.weight_max
        ):
            raise HTTPException(
                status_code=400,
                detail=(
                    "Minimum weight cannot exceed "
                    "maximum weight"
                ),
            )

        db.add(row)
        db.commit()
        db.refresh(row)

        return {
            "id": row.id,
            "fighter_id": row.fighter_id,
            "event_id": row.event_id,
            "available": bool(row.available),
            "message": "Availability saved",
        }


    @router.get("/manager/me/offers")
    def manager_portal_offers(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        active_fighter_ids = db.query(BoxingManagerFighter.fighter_id).filter(
            BoxingManagerFighter.manager_account_id == manager.id,
            BoxingManagerFighter.active.is_(True),
        )

        rows = (
            db.query(BoxingFightOffer)
            .filter(
                or_(
                    BoxingFightOffer.manager_account_id
                    == manager.id,
                    BoxingFightOffer.recipient_user_id
                    == user.id,
                )
            )
            .filter(BoxingFightOffer.fighter_id.in_(active_fighter_ids))
            .order_by(
                BoxingFightOffer.created_at.desc(),
                BoxingFightOffer.id.desc(),
            )
            .all()
        )

        results = []

        for offer in rows:
            results.append({
                "id": offer.id,
                "parent_offer_id": offer.parent_offer_id,
                "version": offer.version or 1,
                "event_id": offer.event_id,
                "fighter_id": offer.fighter_id,
                "opponent_id": offer.opponent_id,
                "recipient_type": offer.recipient_type or "",
                "status": offer.status or "draft",
                "proposed_weight": offer.proposed_weight,
                "rounds": offer.rounds,
                "bout_type": offer.bout_type or "",
                "proposed_purse": offer.proposed_purse or 0,
                "ticket_commission_percent": (
                    offer.ticket_commission_percent or 0
                ),
                "travel_type": offer.travel_type or "",
                "travel_paid_by": offer.travel_paid_by or "",
                "travel_expense": offer.travel_expense or 0,
                "hotel_provided": bool(
                    offer.hotel_provided
                ),
                "hotel_name": offer.hotel_name or "",
                "hotel_nights": offer.hotel_nights or 0,
                "per_diem_daily": offer.per_diem_daily or 0,
                "per_diem_days": offer.per_diem_days or 0,
                "per_diem_total": offer.per_diem_total or 0,
                "additional_terms": (
                    offer.additional_terms or ""
                ),
                "message": offer.message or "",
                "match_score": offer.match_score,
                "bout_id": offer.bout_id,
                "contract_id": offer.contract_id,
                "sent_at": (
                    offer.sent_at.isoformat()
                    if offer.sent_at
                    else None
                ),
                "viewed_at": (
                    offer.viewed_at.isoformat()
                    if offer.viewed_at
                    else None
                ),
                "responded_at": (
                    offer.responded_at.isoformat()
                    if offer.responded_at
                    else None
                ),
                "created_at": (
                    offer.created_at.isoformat()
                    if offer.created_at
                    else None
                ),
            })

        return results



    def manager_offer_for_user(
        db: Session,
        manager,
        user,
        offer_id: int,
    ):
        offer = (
            db.query(BoxingFightOffer)
            .filter(BoxingFightOffer.id == offer_id)
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Fight offer not found",
            )

        allowed = (
            offer.manager_account_id == manager.id
            or offer.recipient_user_id == user.id
        )

        if not allowed:
            raise HTTPException(
                status_code=403,
                detail="Fight offer is not assigned to this manager",
            )

        manager_owns_fighter(
            db,
            manager.id,
            offer.fighter_id,
        )

        return offer


    @router.post("/manager/me/offers/{offer_id}/view")
    def manager_view_offer(
        offer_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        offer = manager_offer_for_user(
            db,
            manager,
            user,
            offer_id,
        )

        if not offer.viewed_at:
            offer.viewed_at = datetime.utcnow()

        if offer.status == "sent":
            offer.status = "viewed"

        db.commit()
        db.refresh(offer)

        return {
            "id": offer.id,
            "status": offer.status,
            "viewed_at": (
                offer.viewed_at.isoformat()
                if offer.viewed_at
                else None
            ),
        }


    @router.post("/manager/me/offers/{offer_id}/accept")
    def manager_accept_offer(
        offer_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        offer = manager_offer_for_user(
            db,
            manager,
            user,
            offer_id,
        )

        if offer.status not in {
            "sent",
            "viewed",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Offer cannot be accepted while "
                    f"status is {offer.status}"
                ),
            )

        now = datetime.utcnow()

        if not offer.viewed_at:
            offer.viewed_at = now

        offer.status = "accepted"
        offer.responded_at = now
        offer.accepted_at = now
        offer.declined_at = None

        db.commit()
        db.refresh(offer)

        return {
            "id": offer.id,
            "status": offer.status,
            "accepted_at": (
                offer.accepted_at.isoformat()
                if offer.accepted_at
                else None
            ),
            "message": "Fight offer accepted",
        }


    @router.post("/manager/me/offers/{offer_id}/decline")
    def manager_decline_offer(
        offer_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        offer = manager_offer_for_user(
            db,
            manager,
            user,
            offer_id,
        )

        if offer.status not in {
            "sent",
            "viewed",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Offer cannot be declined while "
                    f"status is {offer.status}"
                ),
            )

        now = datetime.utcnow()

        if not offer.viewed_at:
            offer.viewed_at = now

        offer.status = "declined"
        offer.responded_at = now
        offer.declined_at = now
        offer.accepted_at = None

        reason = str(
            data.get("reason")
            or data.get("message")
            or ""
        ).strip()

        if reason:
            offer.message = reason

        db.commit()
        db.refresh(offer)

        return {
            "id": offer.id,
            "status": offer.status,
            "declined_at": (
                offer.declined_at.isoformat()
                if offer.declined_at
                else None
            ),
            "message": "Fight offer declined",
        }


    @router.post("/manager/me/offers/{offer_id}/counter")
    def manager_counter_offer(
        offer_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        manager = manager_account_for_user(
            db,
            user,
            create_if_missing=True,
        )

        offer = manager_offer_for_user(
            db,
            manager,
            user,
            offer_id,
        )

        if offer.status not in {
            "sent",
            "viewed",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Offer cannot be countered while "
                    f"status is {offer.status}"
                ),
            )

        def counter_float(name, fallback):
            value = data.get(name)

            if value in (None, ""):
                return fallback

            try:
                parsed = float(value)
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid {name}",
                )

            if parsed < 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"{name} cannot be negative",
                )

            return parsed

        def counter_int(name, fallback):
            value = data.get(name)

            if value in (None, ""):
                return fallback

            try:
                parsed = int(value)
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid {name}",
                )

            if parsed < 0:
                raise HTTPException(
                    status_code=400,
                    detail=f"{name} cannot be negative",
                )

            return parsed

        proposed_weight = counter_float(
            "proposed_weight",
            offer.proposed_weight,
        )

        rounds = counter_int(
            "rounds",
            offer.rounds or 4,
        )

        if rounds < 1:
            raise HTTPException(
                status_code=400,
                detail="Rounds must be at least 1",
            )

        now = datetime.utcnow()

        if not offer.viewed_at:
            offer.viewed_at = now

        offer.status = "countered"
        offer.responded_at = now

        counter = BoxingFightOffer(
            event_id=offer.event_id,
            fighter_id=offer.fighter_id,
            opponent_id=offer.opponent_id,
            manager_account_id=manager.id,
            parent_offer_id=offer.id,
            version=(offer.version or 1) + 1,
            created_by_user_id=user.id,
            recipient_user_id=offer.created_by_user_id,
            recipient_type="matchmaker",
            status="sent",
            proposed_weight=proposed_weight,
            rounds=rounds,
            bout_type=str(
                data.get("bout_type")
                or offer.bout_type
                or "pro"
            ).strip(),
            proposed_purse=counter_float(
                "proposed_purse",
                offer.proposed_purse or 0,
            ),
            ticket_commission_percent=counter_float(
                "ticket_commission_percent",
                offer.ticket_commission_percent or 0,
            ),
            travel_type=str(
                data.get("travel_type")
                if data.get("travel_type") is not None
                else offer.travel_type or ""
            ).strip(),
            travel_paid_by=str(
                data.get("travel_paid_by")
                if data.get("travel_paid_by") is not None
                else offer.travel_paid_by or ""
            ).strip(),
            travel_expense=counter_float(
                "travel_expense",
                offer.travel_expense or 0,
            ),
            hotel_provided=bool(
                data.get(
                    "hotel_provided",
                    offer.hotel_provided,
                )
            ),
            hotel_name=str(
                data.get("hotel_name")
                if data.get("hotel_name") is not None
                else offer.hotel_name or ""
            ).strip(),
            hotel_nights=counter_int(
                "hotel_nights",
                offer.hotel_nights or 0,
            ),
            per_diem_daily=counter_float(
                "per_diem_daily",
                offer.per_diem_daily or 0,
            ),
            per_diem_days=counter_int(
                "per_diem_days",
                offer.per_diem_days or 0,
            ),
            additional_terms=str(
                data.get("additional_terms")
                if data.get("additional_terms") is not None
                else offer.additional_terms or ""
            ).strip(),
            message=str(
                data.get("message") or ""
            ).strip(),
            match_score=offer.match_score,
            sent_at=now,
            viewed_at=None,
            responded_at=None,
        )

        counter.per_diem_total = (
            (counter.per_diem_daily or 0)
            * (counter.per_diem_days or 0)
        )

        db.add(counter)
        db.commit()
        db.refresh(counter)

        return {
            "original_offer_id": offer.id,
            "original_status": offer.status,
            "counter_offer_id": counter.id,
            "counter_version": counter.version,
            "status": counter.status,
            "message": "Counteroffer sent",
        }



    # ============================================================
    # MATCHMAKER / PROMOTER FIGHT OFFERS
    # ============================================================

    def staff_offer_dict(offer):
        return {
            "id": offer.id,
            "parent_offer_id": offer.parent_offer_id,
            "version": offer.version or 1,
            "event_id": offer.event_id,
            "fighter_id": offer.fighter_id,
            "opponent_id": offer.opponent_id,
            "manager_account_id": offer.manager_account_id,
            "created_by_user_id": offer.created_by_user_id,
            "recipient_user_id": offer.recipient_user_id,
            "recipient_type": offer.recipient_type or "",
            "status": offer.status or "draft",
            "proposed_weight": offer.proposed_weight,
            "rounds": offer.rounds or 4,
            "bout_type": offer.bout_type or "pro",
            "proposed_purse": offer.proposed_purse or 0,
            "ticket_commission_percent": (
                offer.ticket_commission_percent or 0
            ),
            "travel_type": offer.travel_type or "",
            "travel_paid_by": offer.travel_paid_by or "",
            "travel_expense": offer.travel_expense or 0,
            "hotel_provided": bool(offer.hotel_provided),
            "hotel_name": offer.hotel_name or "",
            "hotel_nights": offer.hotel_nights or 0,
            "per_diem_daily": offer.per_diem_daily or 0,
            "per_diem_days": offer.per_diem_days or 0,
            "per_diem_total": offer.per_diem_total or 0,
            "additional_terms": offer.additional_terms or "",
            "message": offer.message or "",
            "match_score": offer.match_score,
            "bout_id": offer.bout_id,
            "contract_id": offer.contract_id,
            "sent_at": (
                offer.sent_at.isoformat()
                if offer.sent_at
                else None
            ),
            "viewed_at": (
                offer.viewed_at.isoformat()
                if offer.viewed_at
                else None
            ),
            "responded_at": (
                offer.responded_at.isoformat()
                if offer.responded_at
                else None
            ),
            "accepted_at": (
                offer.accepted_at.isoformat()
                if offer.accepted_at
                else None
            ),
            "declined_at": (
                offer.declined_at.isoformat()
                if offer.declined_at
                else None
            ),
            "withdrawn_at": (
                offer.withdrawn_at.isoformat()
                if offer.withdrawn_at
                else None
            ),
            "expires_at": (
                offer.expires_at.isoformat()
                if offer.expires_at
                else None
            ),
            "created_at": (
                offer.created_at.isoformat()
                if offer.created_at
                else None
            ),
        }


    def offer_float(
        data,
        name,
        default=0,
        *,
        allow_none=False,
    ):
        value = data.get(name)

        if value in ("", None):
            if allow_none:
                return None
            return default

        try:
            parsed = float(value)
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {name}",
            )

        if parsed < 0:
            raise HTTPException(
                status_code=400,
                detail=f"{name} cannot be negative",
            )

        return parsed


    def offer_int(data, name, default=0):
        value = data.get(name)

        if value in ("", None):
            return default

        try:
            parsed = int(float(value))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=f"Invalid {name}",
            )

        if parsed < 0:
            raise HTTPException(
                status_code=400,
                detail=f"{name} cannot be negative",
            )

        return parsed


    @router.get("/offers")
    def list_fight_offers(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        rows = (
            db.query(BoxingFightOffer)
            .order_by(
                BoxingFightOffer.created_at.desc(),
                BoxingFightOffer.id.desc(),
            )
            .all()
        )

        return [staff_offer_dict(row) for row in rows]


    @router.get("/offers/counters")
    def list_fight_counteroffers(
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        rows = (
            db.query(BoxingFightOffer)
            .filter(
                BoxingFightOffer.parent_offer_id.isnot(None)
            )
            .order_by(
                BoxingFightOffer.created_at.desc(),
                BoxingFightOffer.id.desc(),
            )
            .all()
        )

        return [staff_offer_dict(row) for row in rows]


    def attach_offer_bout(db, offer):
        # Serialize all card changes for this event; opposite-corner offers reuse the draft.
        event = db.query(BoxingEvent).filter_by(id=offer.event_id).with_for_update().first()
        if not event:
            raise HTTPException(404, "Event not found")
        ids = [offer.fighter_id, offer.opponent_id]
        rows = db.query(BoxingBout).filter(
            BoxingBout.event_id == event.id,
            BoxingBout.status.notin_(["void", "cancelled", "canceled", "withdrawn", "declined", "rejected", "removed", "deleted"]),
            or_(BoxingBout.red_fighter_id.in_(ids), BoxingBout.blue_fighter_id.in_(ids)),
        ).all()
        if rows:
            if len(rows) != 1 or {rows[0].red_fighter_id, rows[0].blue_fighter_id} != set(ids):
                raise HTTPException(409, "One fighter already has a bout on this event. Remove that bout before offering another opponent.")
            bout = rows[0]
            if bout.status != "draft":
                raise HTTPException(409, "This matchup is already beyond draft. Review the existing bout directly.")
            if (bout.rounds != offer.rounds or bout.bout_type != offer.bout_type
                    or bout.weight_agreed != offer.proposed_weight):
                raise HTTPException(409, "Offer weight, rounds or bout type differ from the existing draft bout. Review the card terms first.")
        else:
            last_order = db.query(func.max(BoxingBout.bout_order)).filter_by(event_id=event.id).scalar() or 0
            bout = BoxingBout(event_id=event.id, red_fighter_id=offer.fighter_id,
                blue_fighter_id=offer.opponent_id, rounds=offer.rounds,
                weight_agreed=offer.proposed_weight, bout_type=offer.bout_type,
                status="draft", bout_order=last_order + 1,
                notes="Match offer pending agreement. This draft is not a confirmed fight.",
                red_purse=offer.proposed_purse or 0, blue_purse=0, match_score=offer.match_score)
            db.add(bout)
            db.flush()
        offer.bout_id = bout.id


    @router.post("/events/{event_id}/bouts/sync")
    def sync_event_bouts(event_id: int, db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        """Idempotent migration of current negotiations; never alters signed contracts."""
        require_staff(user)
        event = db.query(BoxingEvent).filter_by(id=event_id).with_for_update().first()
        if not event:
            raise HTTPException(404, "Event not found")
        if str(event.status or '').lower() in {'completed','finished','archived','cancelled','canceled'}:
            raise HTTPException(409, "Closed events cannot import pending matches")
        rows = db.query(BoxingFightOffer).filter(BoxingFightOffer.event_id == event_id,
            BoxingFightOffer.status.in_(['draft','sent','viewed','accepted'])).order_by(BoxingFightOffer.id.desc()).all()
        linked = 0
        issues = []
        seen = set()
        for offer in rows:
            pair = tuple(sorted([offer.fighter_id, offer.opponent_id or 0]))
            if pair in seen:
                continue
            seen.add(pair)
            if offer.bout_id:
                continue
            try:
                with db.begin_nested():
                    attach_offer_bout(db, offer)
                    db.flush()
                linked += 1
            except HTTPException as exc:
                issues.append({'offer_id': offer.id, 'reason': exc.detail})
        from app.ticketing.automation import ensure_bout_ticket_sellers
        bouts = db.query(BoxingBout).filter_by(event_id=event_id).all()
        sellers = sum(ensure_bout_ticket_sellers(db.connection(), bout) for bout in bouts)
        db.commit()
        return {'linked_matches': linked, 'created_sellers': sellers, 'issues': issues}

    @router.get("/events/{event_id}/bout-selling")
    def event_bout_selling(event_id: int, db: Session = Depends(get_db), user=Depends(current_user_dependency)):
        require_staff(user)
        from app.ticketing.models import EventSeller
        from app.ticketing.sales_links import public_sales_url
        from app.fighter_portal.models import FighterAccount
        rows = db.query(EventSeller).filter_by(event_id=event_id, seller_type='fighter').all()
        accounts = {row.fighter_id for row in db.query(FighterAccount).filter(FighterAccount.fighter_id.in_([s.seller_ref_id for s in rows])).all()}
        return [{'fighter_id': row.seller_ref_id, 'active': row.active,
            'portal_ready': row.seller_ref_id in accounts,
            'ticket_url': public_sales_url(event_id, row.public_code)} for row in rows]

    @router.post("/offers")
    def create_fight_offer(
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        try:
            fighter_id = int(data.get("fighter_id"))
            opponent_id = int(data.get("opponent_id"))
            event_id = int(data.get("event_id"))
        except (TypeError, ValueError):
            raise HTTPException(
                status_code=400,
                detail=(
                    "fighter_id, opponent_id, and event_id "
                    "are required"
                ),
            )

        if fighter_id == opponent_id:
            raise HTTPException(
                status_code=400,
                detail="Pick two different fighters",
            )

        fighter = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == fighter_id)
            .first()
        )

        opponent = (
            db.query(BoxingFighter)
            .filter(BoxingFighter.id == opponent_id)
            .first()
        )

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == event_id)
            .first()
        )

        if not fighter:
            raise HTTPException(
                status_code=404,
                detail="Fighter not found",
            )

        if not opponent:
            raise HTTPException(
                status_code=404,
                detail="Opponent not found",
            )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        manager_account_id = data.get(
            "manager_account_id"
        )

        assignment = None
        manager = None

        if manager_account_id not in (None, ""):
            try:
                manager_account_id = int(
                    manager_account_id
                )
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid manager_account_id",
                )

            manager = (
                db.query(BoxingManagerAccount)
                .filter(
                    BoxingManagerAccount.id
                    == manager_account_id
                )
                .first()
            )

            if not manager or not manager.active:
                raise HTTPException(
                    status_code=404,
                    detail="Active manager account not found",
                )

            assignment = (
                db.query(BoxingManagerFighter)
                .filter(
                    BoxingManagerFighter.manager_account_id
                    == manager.id,
                    BoxingManagerFighter.fighter_id
                    == fighter_id,
                    BoxingManagerFighter.active.is_(True),
                )
                .first()
            )

            if not assignment:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Selected manager is not assigned "
                        "to this fighter"
                    ),
                )
        else:
            assignment = (
                db.query(BoxingManagerFighter)
                .filter(
                    BoxingManagerFighter.fighter_id
                    == fighter_id,
                    BoxingManagerFighter.active.is_(True),
                )
                .order_by(
                    BoxingManagerFighter.id.desc()
                )
                .first()
            )

            if assignment:
                manager = (
                    db.query(BoxingManagerAccount)
                    .filter(
                        BoxingManagerAccount.id
                        == assignment.manager_account_id,
                        BoxingManagerAccount.active.is_(True),
                    )
                    .first()
                )

        recipient_user_id = data.get(
            "recipient_user_id"
        )

        if recipient_user_id not in (None, ""):
            try:
                recipient_user_id = int(
                    recipient_user_id
                )
            except (TypeError, ValueError):
                raise HTTPException(
                    status_code=400,
                    detail="Invalid recipient_user_id",
                )
        elif manager:
            recipient_user_id = manager.user_id
        else:
            recipient_user_id = None

        recipient_type = (
            "manager"
            if manager
            else str(
                data.get("recipient_type")
                or "fighter"
            ).strip().lower()
        )

        proposed_weight = offer_float(
            data,
            "proposed_weight",
            allow_none=True,
        )

        rounds = offer_int(
            data,
            "rounds",
            4,
        )

        if rounds < 1:
            raise HTTPException(
                status_code=400,
                detail="Rounds must be at least 1",
            )

        commission = offer_float(
            data,
            "ticket_commission_percent",
            0,
        )

        if commission > 100:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Ticket sales commission must be "
                    "between 0% and 100%"
                ),
            )

        send_now = data.get("send", True)

        if isinstance(send_now, str):
            send_now = (
                send_now.strip().lower()
                not in {"0", "false", "no", "off"}
            )
        else:
            send_now = bool(send_now)

        now = datetime.utcnow()

        offer = BoxingFightOffer(
            event_id=event.id,
            fighter_id=fighter.id,
            opponent_id=opponent.id,
            manager_account_id=(
                manager.id
                if manager
                else None
            ),
            parent_offer_id=None,
            version=1,
            created_by_user_id=user.id,
            recipient_user_id=recipient_user_id,
            recipient_type=recipient_type,
            status="sent" if send_now else "draft",
            proposed_weight=proposed_weight,
            rounds=rounds,
            bout_type=str(
                data.get("bout_type") or "pro"
            ).strip(),
            proposed_purse=offer_float(
                data,
                "proposed_purse",
                0,
            ),
            ticket_commission_percent=commission,
            travel_type=str(
                data.get("travel_type") or ""
            ).strip(),
            travel_paid_by=str(
                data.get("travel_paid_by") or ""
            ).strip(),
            travel_expense=offer_float(
                data,
                "travel_expense",
                0,
            ),
            hotel_provided=bool(
                data.get("hotel_provided", False)
            ),
            hotel_name=str(
                data.get("hotel_name") or ""
            ).strip(),
            hotel_nights=offer_int(
                data,
                "hotel_nights",
                0,
            ),
            per_diem_daily=offer_float(
                data,
                "per_diem_daily",
                0,
            ),
            per_diem_days=offer_int(
                data,
                "per_diem_days",
                0,
            ),
            additional_terms=str(
                data.get("additional_terms") or ""
            ).strip(),
            message=str(
                data.get("message") or ""
            ).strip(),
            match_score=(
                offer_int(data, "match_score", 0)
                if data.get("match_score")
                not in (None, "")
                else None
            ),
            sent_at=now if send_now else None,
        )

        offer.per_diem_total = (
            (offer.per_diem_daily or 0)
            * (offer.per_diem_days or 0)
        )

        attach_offer_bout(db, offer)
        db.add(offer)
        db.commit()
        db.refresh(offer)

        return staff_offer_dict(offer)


    @router.post("/offers/{offer_id}/send")
    def send_existing_fight_offer(
        offer_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        offer = (
            db.query(BoxingFightOffer)
            .filter(BoxingFightOffer.id == offer_id)
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Fight offer not found",
            )

        if offer.status != "draft":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Only draft offers can be sent"
                ),
            )

        if (
            offer.recipient_type == "manager"
            and not offer.manager_account_id
        ):
            raise HTTPException(
                status_code=400,
                detail="Manager recipient is missing",
            )

        now = datetime.utcnow()
        offer.status = "sent"
        offer.sent_at = now

        db.commit()
        db.refresh(offer)

        return staff_offer_dict(offer)


    @router.post("/offers/{offer_id}/view")
    def staff_view_fight_offer(
        offer_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        offer = (
            db.query(BoxingFightOffer)
            .filter(BoxingFightOffer.id == offer_id)
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Fight offer not found",
            )

        if not offer.viewed_at:
            offer.viewed_at = datetime.utcnow()

        if (
            offer.status == "sent"
            and offer.recipient_type == "matchmaker"
        ):
            offer.status = "viewed"

        db.commit()
        db.refresh(offer)

        return staff_offer_dict(offer)


    @router.post("/offers/{offer_id}/accept-counter")
    def accept_manager_counteroffer(
        offer_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        offer = (
            db.query(BoxingFightOffer)
            .filter(BoxingFightOffer.id == offer_id)
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Fight offer not found",
            )

        if offer.parent_offer_id is None:
            raise HTTPException(
                status_code=400,
                detail="This offer is not a counteroffer",
            )

        if offer.recipient_type != "matchmaker":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Counteroffer is not addressed "
                    "to the matchmaker"
                ),
            )

        if (
            offer.recipient_user_id
            and user.role == "matchmaker"
            and offer.recipient_user_id != user.id
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    "Counteroffer belongs to another "
                    "matchmaker"
                ),
            )

        if offer.status not in {
            "sent",
            "viewed",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Counteroffer cannot be accepted "
                    f"while status is {offer.status}"
                ),
            )

        now = datetime.utcnow()

        if not offer.viewed_at:
            offer.viewed_at = now

        offer.status = "accepted"
        offer.responded_at = now
        offer.accepted_at = now

        db.commit()
        db.refresh(offer)

        return staff_offer_dict(offer)


    @router.post("/offers/{offer_id}/withdraw")
    def withdraw_fight_offer(
        offer_id: int,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        offer = (
            db.query(BoxingFightOffer)
            .filter(BoxingFightOffer.id == offer_id)
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Fight offer not found",
            )

        if offer.status not in {
            "draft",
            "sent",
            "viewed",
        }:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Offer cannot be withdrawn while "
                    f"status is {offer.status}"
                ),
            )

        now = datetime.utcnow()

        offer.status = "withdrawn"
        offer.withdrawn_at = now
        offer.responded_at = now

        db.commit()
        db.refresh(offer)

        return staff_offer_dict(offer)


    @router.post("/offers/{offer_id}/convert")
    def convert_accepted_offer(
        offer_id: int,
        data: dict,
        db: Session = Depends(get_db),
        user=Depends(current_user_dependency),
    ):
        require_staff(user)

        offer = (
            db.query(BoxingFightOffer)
            .filter(BoxingFightOffer.id == offer_id)
            .first()
        )

        if not offer:
            raise HTTPException(
                status_code=404,
                detail="Fight offer not found",
            )

        if offer.status != "accepted":
            raise HTTPException(
                status_code=400,
                detail=(
                    "Only an accepted offer can be "
                    "converted to a bout"
                ),
            )

        if not offer.event_id:
            raise HTTPException(
                status_code=400,
                detail="Offer must have an event",
            )

        if not offer.opponent_id:
            raise HTTPException(
                status_code=400,
                detail="Offer must have an opponent",
            )

        event = (
            db.query(BoxingEvent)
            .filter(BoxingEvent.id == offer.event_id)
            .with_for_update().first()
        )

        db.refresh(offer)
        if not event or offer.event_id != event.id or offer.fighter_id == offer.opponent_id:
            raise HTTPException(status_code=409, detail="Review the event and fighter pairing before continuing")
        if offer.status != "accepted":
            raise HTTPException(status_code=409, detail="Offer changed; refresh before continuing")
        if offer.bout_id and offer.contract_id:
            return {
                "offer": staff_offer_dict(offer),
                "bout": {"id": offer.bout_id},
                "contract": {"id": offer.contract_id},
                "already_converted": True,
            }
        if offer.contract_id and not offer.bout_id:
            raise HTTPException(status_code=409, detail="This offer has an incomplete card link; ask staff to review it")

        fighter = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == offer.fighter_id
            )
            .first()
        )

        opponent = (
            db.query(BoxingFighter)
            .filter(
                BoxingFighter.id == offer.opponent_id
            )
            .first()
        )

        if not event:
            raise HTTPException(
                status_code=404,
                detail="Event not found",
            )

        if not fighter or not opponent:
            raise HTTPException(
                status_code=404,
                detail="Fighter information missing",
            )

        conflicts = (
            db.query(BoxingBout)
            .filter(
                BoxingBout.event_id == event.id,
                BoxingBout.status.notin_(
                    ["void", "cancelled", "canceled", "withdrawn", "declined", "rejected", "removed", "deleted"]
                ),
                or_(
                    BoxingBout.red_fighter_id.in_(
                        [fighter.id, opponent.id]
                    ),
                    BoxingBout.blue_fighter_id.in_(
                        [fighter.id, opponent.id]
                    ),
                ),
            )
            .all()
        )

        if offer.bout_id and not any(row.id == offer.bout_id for row in conflicts):
            raise HTTPException(409, "The linked bout was removed or cancelled. Create a new offer for the replacement matchup.")

        reusable = None
        if conflicts:
            if len(conflicts) != 1 or {conflicts[0].red_fighter_id, conflicts[0].blue_fighter_id} != {fighter.id, opponent.id}:
                raise HTTPException(status_code=409, detail="One fighter is already booked against another opponent on this event")
            reusable = conflicts[0]
            if reusable.status != "draft":
                raise HTTPException(status_code=409, detail="This matchup is already on the card; review its contracts directly")
            same_weight = (
                reusable.weight_agreed is None and offer.proposed_weight is None
            ) or (
                reusable.weight_agreed is not None
                and offer.proposed_weight is not None
                and abs(float(reusable.weight_agreed) - float(offer.proposed_weight)) <= .001
            )
            if (
                int(reusable.rounds or 4) != int(offer.rounds or 4)
                or reusable.bout_type != (offer.bout_type or "pro")
                or not same_weight
            ):
                raise HTTPException(status_code=409, detail="Accepted rounds, weight or bout type differ from the draft card. Review the terms before continuing")
            if db.query(BoxingContract).filter(BoxingContract.bout_id == reusable.id, BoxingContract.fighter_id == fighter.id).first():
                raise HTTPException(status_code=409, detail="This fighter already has a contract for the draft bout. Review it in Contracts; it has not been overwritten")

        corner = str(
            data.get("corner") or "red"
        ).strip().lower()

        if corner not in {"red", "blue"}:
            raise HTTPException(
                status_code=400,
                detail="Corner must be red or blue",
            )

        purse = float(
            offer.proposed_purse or 0
        )

        if corner == "red":
            red_fighter_id = fighter.id
            blue_fighter_id = opponent.id
            red_purse = purse
            blue_purse = 0
        else:
            red_fighter_id = opponent.id
            blue_fighter_id = fighter.id
            red_purse = 0
            blue_purse = purse

        if reusable:
            bout = reusable
            corner = "red" if bout.red_fighter_id == fighter.id else "blue"
            if corner == "red":
                bout.red_purse = purse
            else:
                bout.blue_purse = purse
        else:
            bout = BoxingBout(
                event_id=event.id,
                red_fighter_id=red_fighter_id,
                blue_fighter_id=blue_fighter_id,
                weight_agreed=offer.proposed_weight,
                rounds=offer.rounds or 4,
                bout_type=offer.bout_type or "pro",
                status="draft",
                red_purse=red_purse,
                blue_purse=blue_purse,
                match_score=offer.match_score,
            )

            db.add(bout)

        try:
            db.flush()

            offer.bout_id = bout.id

            contract_data = {
                "rounds": offer.rounds or 4,
                "maximum_weight":
                    offer.proposed_weight,
                "gross_purse":
                    offer.proposed_purse or 0,
                "ticket_commission_percent":
                    offer.ticket_commission_percent or 0,
                "travel_type":
                    offer.travel_type or "",
                "travel_paid_by":
                    offer.travel_paid_by or "",
                "travel_expense":
                    offer.travel_expense or 0,
                "hotel_provided": (
                    "Yes"
                    if offer.hotel_provided
                    else "No"
                ),
                "hotel_name":
                    offer.hotel_name or "",
                "hotel_nights":
                    offer.hotel_nights or 0,
                "per_diem_daily":
                    offer.per_diem_daily or 0,
                "per_diem_days":
                    offer.per_diem_days or 0,
                "additional_terms":
                    offer.additional_terms or "",
                "status": "generated",
            }

            db.info["defer_contract_commit"] = True

            try:
                contract_result = generate_bout_contract(
                    bout.id,
                    corner,
                    contract_data,
                    db,
                    user,
                )
            finally:
                db.info.pop("defer_contract_commit", None)

            contract_id = contract_result.get("id")

            if not contract_id:
                raise HTTPException(
                    status_code=500,
                    detail=(
                        "Contract was not created "
                        "for accepted offer"
                    ),
                )

            offer.contract_id = int(contract_id)

            db.commit()
            db.refresh(offer)
            db.refresh(bout)

        except Exception:
            db.rollback()
            raise

        return {
            "offer": staff_offer_dict(offer),
            "bout": {
                "id": bout.id,
                "event_id": bout.event_id,
                "red_fighter_id": bout.red_fighter_id,
                "blue_fighter_id": bout.blue_fighter_id,
                "weight_agreed": bout.weight_agreed,
                "rounds": bout.rounds,
                "bout_type": bout.bout_type,
                "status": bout.status,
                "red_purse": bout.red_purse or 0,
                "blue_purse": bout.blue_purse or 0,
            },
            "contract": contract_result,
        }


    return router










