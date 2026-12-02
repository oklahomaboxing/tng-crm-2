import MemberVideoLibrary from '../components/members/MemberVideoLibrary';
import AssignMembershipDialog from '../components/members/AssignMembershipDialog';
import { memberDate, membershipCategory } from "../utils/membershipStatus";
import { simpleMemberNumber } from "../utils/memberNumber";
﻿import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Grid,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import { QRCodeCanvas } from "qrcode.react";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function MemberProfile({ member, onBack }) {
  const [memberData, setMemberData] = useState(member);
  const [tab, setTab] = useState("Profile");
  const [attendance, setAttendance] = useState(null);
  const [payments, setPayments] = useState(null);
  const [error, setError] = useState("");
  const [showQr, setShowQr] = useState(false);
  const [assignOpen,setAssignOpen]=useState(false);
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({});
  const [loginInviteLoading, setLoginInviteLoading] = useState(false);
  const [inviteStatus, setInviteStatus] = useState(null);
  const [resetEmailOpen,setResetEmailOpen]=useState(false),[activationEmail,setActivationEmail]=useState(''),[activationError,setActivationError]=useState(''),[activationNotice,setActivationNotice]=useState('');
  const activationLock=useRef(false);
  async function resetActivationEmail(){
    if(activationLock.current)return;activationLock.current=true;setLoginInviteLoading(true);setActivationError('');
    try{const r=await fetch(`${API}/api/member/admin/reset-activation`,{method:'POST',headers:{Authorization:`Bearer ${localStorage.getItem('token')}`,'Content-Type':'application/json'},body:JSON.stringify({member_id:memberData.id,email:activationEmail.trim(),replace_existing:true})});const d=await r.json();if(!r.ok || !d.email_sent)throw new Error(typeof d.detail==='string'?d.detail:'Enter a valid, unique email address.');setMemberData(old=>({...old,email:d.email}));setActivationNotice('A fresh activation email was sent. Previous activation links are no longer valid.');setResetEmailOpen(false);await loadInviteStatus();}catch(e){setActivationError(e.message);}finally{activationLock.current=false;setLoginInviteLoading(false);}
  }

  useEffect(() => {
    setMemberData(member);
  }, [member]);

  useEffect(() => {
    if (memberData?.id) {
      loadInviteStatus();
    }
  }, [memberData?.id]);

  useEffect(() => {
    if (tab === "Attendance") loadAttendance();
    if (tab === "Payments") loadPayments();
  }, [tab]);

  const qrValue = useMemo(
    () =>
      memberData?.barcode ||
      (memberData?.member_number || "").replaceAll("-", "") ||
      memberData?.qr_code || "",
    [memberData]
  );

  if (!memberData) return null;

  const fullName = `${memberData.first_name || ""} ${memberData.last_name || ""}`.trim();
  const category = membershipCategory(memberData);
  const isActive = ['active','expiring'].includes(category);
  const membershipLabel = ({active:'Active',expiring:'Expiring soon',expired:'Expired',inactive:'Inactive',contact:'Contact — no membership',review:'Membership review'})[category];

  function photoSrc() {
    if (!memberData.photo_url) return "";
    return memberData.photo_url.startsWith("http")
      ? memberData.photo_url
      : `${API}${memberData.photo_url}`;
  }

  async function loadMember() {
    const response = await fetch(`${API}/api/members/${memberData.id}`, {
      headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
    });
    const data = await response.json();
    if (response.ok) setMemberData(data);
  }

  async function loadAttendance() {
    setError("");
    const response = await fetch(
      `${API}/api/members/${memberData.id}/attendance`,
      { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } }
    );
    const data = await response.json();
    if (!response.ok) return setError(data.detail || "Could not load attendance");
    setAttendance(data);
  }

  async function loadPayments() {
    setError("");
    const response = await fetch(
      `${API}/api/members/${memberData.id}/payments`,
      { headers: { Authorization: `Bearer ${localStorage.getItem("token")}` } }
    );
    const data = await response.json();
    if (!response.ok) return setError(data.detail || "Could not load payments");
    setPayments(data);
  }

  async function checkInMember() {
    const response = await fetch(`${API}/api/checkin`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("token")}`,
      },
      body: JSON.stringify({ code: qrValue }),
    });
    const data = await response.json();
    if (!response.ok) return alert(data.detail || "Check-in failed");
    alert(`${data.member.name} checked in successfully`);
    loadMember();
  }

  async function uploadPhoto(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);

    const response = await fetch(`${API}/api/members/${memberData.id}/photo`, {
      method: "POST",
      headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
      body: formData,
    });
    const data = await response.json();
    if (!response.ok) return alert(data.detail || "Photo upload failed");
    loadMember();
  }

  function startEdit() {
    setEditForm({
      first_name: memberData.first_name || "",
      last_name: memberData.last_name || "",
      email: memberData.email || "",
      phone: memberData.phone || "",
      membership_type: memberData.membership_type || "",
      membership_status: memberData.membership_status || "active",
      membership_end: memberData.membership_end
        ? memberData.membership_end.slice(0, 10)
        : "",
      assigned_coach: memberData.assigned_coach || "",
      emergency_contact: memberData.emergency_contact || "",
      emergency_phone: memberData.emergency_phone || "",
      notes: memberData.notes || "",
    });
    setEditing(true);
  }

  async function saveEdit() {
    const payload = { ...editForm };

    if (payload.membership_end) {
      const today = new Date();
      const localToday = [
        today.getFullYear(),
        String(today.getMonth() + 1).padStart(2, "0"),
        String(today.getDate()).padStart(2, "0"),
      ].join("-");

      payload.membership_status =
        payload.membership_end >= localToday ? "active" : "expired";
    }

    const response = await fetch(`${API}/api/members/${memberData.id}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("token")}`,
      },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) return alert(data.detail || "Could not update member");
    setMemberData(data);
    setEditing(false);
  }

  async function loadInviteStatus() {
    try {
      const response = await fetch(
        `${API}/api/member/admin/${memberData.id}/invite-status`,
        {
          headers: {
            Authorization: `Bearer ${localStorage.getItem("token")}`,
          },
        }
      );

      const data = await response.json();

      if (response.ok) {
        setInviteStatus(data);
      }
    } catch (err) {
      console.error("Could not load invite status", err);
    }
  }

  async function activateMemberLogin() {
    if (!memberData.email || !memberData.email.trim()) {
      alert("This member needs an email address before login can be activated.");
      return;
    }

    try {
      setLoginInviteLoading(true);

      const response = await fetch(`${API}/api/member/admin/invite`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
        body: JSON.stringify({
          member_id: memberData.id,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not create member login invitation.");
      }

      if (data.already_sent) {
        await loadInviteStatus();

        alert(
          `Activation email was already sent to:\n\n${data.email}\n\nA new invitation cannot be sent until the current invitation expires.`
        );

        return;
      }

      const activationUrl =
        data.activation_url ||
        `${window.location.origin}${data.activation_path}`;

      if (data.email_sent) {
        await loadInviteStatus();

        alert(
          `Activation email sent successfully to:\n\n${data.email}`
        );
      } else {
        try {
          await navigator.clipboard.writeText(activationUrl);
          alert(
            `Activation link was created, but the email could not be sent.\n\nReason: ${data.email_error || "Unknown email error"}\n\nThe activation link has been copied to your clipboard:\n\n${activationUrl}`
          );
        } catch {
          alert(
            `Activation link was created, but the email could not be sent.\n\nReason: ${data.email_error || "Unknown email error"}\n\nActivation link:\n${activationUrl}`
          );
        }
      }
    } catch (err) {
      alert(err.message || "Could not activate member login.");
    } finally {
      setLoginInviteLoading(false);
    }
  }

  async function setMemberPortalAccess(enabled) {
    const action = enabled ? "reactivate" : "deactivate";

    if (
      !window.confirm(
        `Are you sure you want to ${action} this member's portal account?`
      )
    ) {
      return;
    }

    try {
      setLoginInviteLoading(true);

      const response = await fetch(
        `${API}/api/member/admin/${memberData.id}/portal-access`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${localStorage.getItem("token")}`,
          },
          body: JSON.stringify({ enabled }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not update member portal access."
        );
      }

      await loadInviteStatus();

      alert(data.message || "Member portal access updated.");
    } catch (err) {
      alert(
        err.message || "Could not update member portal access."
      );
    } finally {
      setLoginInviteLoading(false);
    }
  }


  async function openMemberPortal() {
    const previewWindow = window.open("", "_blank");

    if (!previewWindow) {
      alert("Please allow pop-ups so TNGOS can open the Member Portal.");
      return;
    }

    previewWindow.document.write(
      "<p style='font-family:Arial;padding:24px'>Opening Member Portal...</p>"
    );

    try {
      const response = await fetch(
        `${API}/api/member/admin/${memberData.id}/preview-token`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${localStorage.getItem("token")}`,
          },
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.detail || "Could not open Member Portal."
        );
      }

      previewWindow.sessionStorage.setItem(
        "memberPreviewToken",
        data.token
      );

      previewWindow.location.href = "/member/preview";
    } catch (err) {
      previewWindow.close();

      alert(
        err.message || "Could not open Member Portal."
      );
    }
  }


  function downloadQrCode() {
    const canvas = document.getElementById("tng-member-qr");
    if (!canvas) return;
    const link = document.createElement("a");
    link.download = `${fullName.replace(/[^a-z0-9]/gi, "-").toLowerCase()}-tng-qr.png`;
    link.href = canvas.toDataURL("image/png");
    link.click();
  }

  return (
    <Box>
      <Dialog open={resetEmailOpen} onClose={()=>{if(!loginInviteLoading)setResetEmailOpen(false);}} fullWidth maxWidth="sm"><DialogTitle>Reset activation email</DialogTitle><DialogContent><Typography sx={{mb:2}}>Correct the email address and send a fresh activation link. You can keep the same address to resend. This does not change membership or payment status.</Typography><TextField autoFocus fullWidth type="email" label="Member email" value={activationEmail} disabled={loginInviteLoading} onChange={e=>setActivationEmail(e.target.value)}/>{activationError&&<Typography color="error" sx={{mt:2}}>{activationError}</Typography>}</DialogContent><DialogActions><Button disabled={loginInviteLoading} onClick={()=>setResetEmailOpen(false)}>Cancel</Button><Button variant="contained" disabled={loginInviteLoading||!activationEmail.trim()} onClick={resetActivationEmail}>{loginInviteLoading?'Sending…':'Save email & send activation'}</Button></DialogActions></Dialog>
      {activationNotice&&<Typography color="success.main" role="status">{activationNotice}</Typography>}
      {assignOpen && <AssignMembershipDialog member={memberData} onClose={()=>setAssignOpen(false)} onSaved={loadMember}/>}
      <Button variant="outlined" color="error" onClick={onBack} sx={{ mb: 2 }}>
        Back to Members
      </Button>

      <Card sx={{ borderRadius: 4, mb: 3, overflow: "hidden" }}>
        <Box sx={{ bgcolor: "#0b0b0f", color: "white", p: 3 }}>
          <Typography variant="h5" fontWeight="bold">MEMBER PROFILE</Typography>
        </Box>

        <CardContent>
          <Grid container spacing={3} alignItems="center">
            <Grid item xs={12} md={3}>
              <Box sx={{
                width: 170, height: 170, borderRadius: "50%", bgcolor: "#111",
                color: "white", display: "flex", alignItems: "center",
                justifyContent: "center", fontSize: 60, fontWeight: "bold",
                border: "5px solid #d71920", overflow: "hidden",
                mx: { xs: "auto", md: 0 }
              }}>
                {memberData.photo_url ? (
                  <img src={photoSrc()} alt={fullName}
                    style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                ) : (fullName[0] || "?").toUpperCase()}
              </Box>

              <Button fullWidth variant="outlined" color="error"
                component="label" sx={{ mt: 2 }}>
                Upload Photo
                <input hidden type="file" accept="image/*" onChange={uploadPhoto} />
              </Button>
            </Grid>

            <Grid item xs={12} md={5}>
              <Typography variant="h4" fontWeight="bold">{fullName}</Typography>
              <Typography color="text.secondary" sx={{ mt: 1 }}>
                Member # {simpleMemberNumber(memberData.member_number) || "-"}
              </Typography>
              <Typography sx={{ mt: 1 }}>
                {memberData.membership_type || "Membership"}
              </Typography>
              <Chip sx={{ mt: 2, fontWeight: "bold" }}
                color={isActive ? "success" : "warning"}
                label={membershipLabel} />
            </Grid>

            <Grid item xs={12} md={4}>
              <Stack spacing={1}>
                <Button variant="contained" color="success" onClick={checkInMember}>
                  Check In
                </Button>
                <Button variant="contained" color="error" onClick={() => setShowQr(true)}>
                  Show Check-In QR
                </Button>
                {localStorage.getItem("role") === "admin" && <Button variant="contained" onClick={()=>setAssignOpen(true)}>Membership & Rate</Button>}
                <Button variant="outlined" color="error" onClick={startEdit}>
                  Edit Member
                </Button>

                {inviteStatus && (!inviteStatus.activated || inviteStatus.needs_password_setup) && <Button onClick={()=>{setActivationEmail(memberData.email||'');setActivationError('');setResetEmailOpen(true);}} disabled={loginInviteLoading}>Reset email & resend activation</Button>}
                {inviteStatus?.needs_password_setup && <Button onClick={activateMemberLogin} disabled={loginInviteLoading}>Send Password Setup</Button>}
                {inviteStatus?.status === "active" ? (
                  <>
                    <Button
                      variant="contained"
                      color="primary"
                      onClick={openMemberPortal}
                      disabled={loginInviteLoading}
                    >
                      Login as Member
                    </Button>

                    <Button
                      variant="outlined"
                      color="error"
                      onClick={() => setMemberPortalAccess(false)}
                      disabled={loginInviteLoading}
                    >
                      Deactivate Account
                    </Button>
                  </>
                ) : inviteStatus?.status === "disabled" ? (
                  <Button
                    variant="contained"
                    color="success"
                    onClick={() => setMemberPortalAccess(true)}
                    disabled={loginInviteLoading}
                  >
                    {loginInviteLoading
                      ? "Updating Account..."
                      : "Reactivate Account"}
                  </Button>
                ) : (
                  <Button
                    variant="contained"
                    color="primary"
                    onClick={activateMemberLogin}
                    disabled={
                      loginInviteLoading ||
                      inviteStatus?.status === "invite_sent" ||
                      !memberData.email ||
                      !memberData.email.trim()
                    }
                  >
                    {loginInviteLoading
                      ? "Creating Login..."
                      : inviteStatus?.status === "invite_sent"
                      ? "Invite Already Sent"
                      : memberData.email && memberData.email.trim()
                      ? "Activate Login"
                      : "Email Required"}
                  </Button>
                )}
              </Stack>
            </Grid>
          </Grid>
        </CardContent>
      </Card>

      <Card sx={{ borderRadius: 3, mb: 3 }}>
        <CardContent>
          <Stack direction="row" spacing={1} flexWrap="wrap">
            {["Profile", "Attendance", "Payments", "Video Library"].map((item) => (
              <Button key={item} color="error"
                variant={tab === item ? "contained" : "outlined"}
                onClick={() => setTab(item)} sx={{ mb: 1 }}>
                {item}
              </Button>
            ))}
          </Stack>
        </CardContent>
      </Card>

      {editing && (
        <Card sx={{ borderRadius: 3, mb: 3 }}>
          <CardContent>
            <Typography variant="h6" fontWeight="bold">Edit Member</Typography>
            <Divider sx={{ my: 2 }} />
            <Grid container spacing={2}>
              {[
                ["first_name", "First Name"], ["last_name", "Last Name"],
                ["email", "Email"], ["phone", "Phone"],
                ["membership_type", "Membership Type"],
                ["membership_status", "Membership Status"],
                ["assigned_coach", "Assigned Coach"],
                ["emergency_contact", "Emergency Contact"],
                ["emergency_phone", "Emergency Phone"], ["notes", "Notes"],
              ].map(([field, label]) => (
                <Grid item xs={12} md={6} key={field}>
                  <TextField
                    fullWidth
                    label={label}
                    value={editForm[field] || ""}
                    onChange={(e) =>
                      setEditForm({
                        ...editForm,
                        [field]: e.target.value,
                      })
                    }
                  />
                </Grid>
              ))}

              <Grid item xs={12} md={6}>
                <TextField
                  fullWidth
                  type="date"
                  label="Membership Expiration Date"
                  value={editForm.membership_end || ""}
                  InputLabelProps={{ shrink: true }}
                  onChange={(e) =>
                    setEditForm({
                      ...editForm,
                      membership_end: e.target.value,
                    })
                  }
                />
              </Grid>
            </Grid>
            <Stack direction="row" spacing={2} sx={{ mt: 2 }}>
              <Button variant="contained" color="error" onClick={saveEdit}>Save</Button>
              <Button variant="outlined" onClick={() => setEditing(false)}>Cancel</Button>
            </Stack>
          </CardContent>
        </Card>
      )}

      {error && <Typography color="error" sx={{ mb: 2 }}>{error}</Typography>}

      {tab === "Profile" && (
        <Grid container spacing={3}>
          <Grid item xs={12} md={6}>
            <InfoCard title="Contact">
              <Typography><b>Email:</b> {memberData.email || "-"}</Typography>
              <Typography><b>Phone:</b> {memberData.phone || "-"}</Typography>
              <Typography><b>Coach:</b> {memberData.assigned_coach || "-"}</Typography>
              <Typography><b>Emergency:</b> {memberData.emergency_contact || "-"}</Typography>
            </InfoCard>
          </Grid>
          <Grid item xs={12} md={6}>
            <InfoCard title="Membership">
              <Typography><b>Plan:</b> {memberData.membership_type || "-"}</Typography>
              {memberData.assigned_rate!=null && <Typography><b>Agreed rate:</b> ${Number(memberData.assigned_rate).toFixed(2)}{memberData.assigned_months ? ` / ${memberData.assigned_months} month(s)` : ""}</Typography>}
              <Typography><b>Status:</b> {membershipLabel}</Typography>
              <Typography><b>Starts:</b> {memberData.membership_start ? memberDate(memberData.membership_start)?.toLocaleDateString() : "-"}</Typography>
              <Typography><b>Expires:</b> {memberData.membership_end ? memberDate(memberData.membership_end)?.toLocaleDateString() : "-"}</Typography>
            </InfoCard>
          </Grid>
        </Grid>
      )}

      {tab === "Video Library" && <MemberVideoLibrary memberId={memberData.id}/>}

      {tab === "Attendance" && (
        <InfoCard title="Attendance History">
          <Typography variant="h4" fontWeight="bold" sx={{ mb: 2 }}>
            {attendance?.total_checkins ?? memberData.total_checkins ?? 0} Check-ins
          </Typography>
          <Stack spacing={1}>
            {(attendance?.attendance || []).map((row) => (
              <Card key={row.id} sx={{ p: 2 }}>
                {row.checkin_time ? new Date(row.checkin_time).toLocaleString() : "-"}
              </Card>
            ))}
          </Stack>
        </InfoCard>
      )}

      {tab === "Payments" && (
        <InfoCard title="Payment History">
          <Typography variant="h4" fontWeight="bold" sx={{ mb: 2 }}>
            ${Number(payments?.lifetime_value || 0).toFixed(2)}
          </Typography>
          <Stack spacing={1}>
            {(payments?.payments || []).map((payment) => (
              <Card key={payment.id} sx={{ p: 2 }}>
                <Typography fontWeight="bold">
                  ${Number(payment.amount || 0).toFixed(2)}
                </Typography>
                <Typography color="text.secondary">
                  {payment.purchase_description || payment.membership || "Purchase"} · {payment.sale_date ? new Date(payment.sale_date).toLocaleString() : ""}
                </Typography>
                {payment.clover_order_id && payment.purchase_source!=='clover' && <Typography variant="caption">Saved product — Clover item details are not available yet.</Typography>}
              </Card>
            ))}
          </Stack>
        </InfoCard>
      )}

      <Dialog open={showQr} onClose={() => setShowQr(false)} fullWidth maxWidth="sm">
        <DialogTitle sx={{ textAlign: "center", bgcolor: "#0b0b0f", color: "white", fontWeight: 900 }}>
          TNG MEMBER CHECK-IN
        </DialogTitle>
        <DialogContent sx={{ textAlign: "center", py: 4 }}>
          <Typography variant="h4" fontWeight="bold">{fullName}</Typography>
          <Typography color="text.secondary" sx={{ mb: 3 }}>
            {simpleMemberNumber(memberData.member_number) || qrValue}
          </Typography>

          <Box sx={{ display: "inline-flex", p: 2, bgcolor: "white", border: "4px solid #111", borderRadius: 3 }}>
            <QRCodeCanvas id="tng-member-qr" value={qrValue}
              size={300} level="H" includeMargin />
          </Box>

          <Typography sx={{ mt: 3, fontWeight: 700 }}>
            Enter your member number on the entrance check-in screen.
          </Typography>
        </DialogContent>
        <DialogActions sx={{ p: 3 }}>
          <Button fullWidth variant="contained" color="error" onClick={downloadQrCode}>
            Save to Phone
          </Button>
          <Button fullWidth variant="outlined" onClick={() => setShowQr(false)}>
            Close
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}

function InfoCard({ title, children }) {
  return (
    <Card sx={{ borderRadius: 3 }}>
      <CardContent>
        <Typography variant="h6" fontWeight="bold">{title}</Typography>
        <Divider sx={{ my: 2 }} />
        {children}
      </CardContent>
    </Card>
  );
}



