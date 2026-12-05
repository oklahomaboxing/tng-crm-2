import {ticketSellerFromLocation,legacyPhoneTicketEvent} from './services/ticketLinks';


import React, { lazy, Suspense, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  CssBaseline,
  Link,
  Stack,
  TextField,
  ThemeProvider,
  Typography,
} from "@mui/material";
import SportsMmaRoundedIcon from "@mui/icons-material/SportsMmaRounded";

import AppShell from "./layout/AppShell.jsx";
import { staySignedIn, saveStaySignedIn, rememberValidSession } from "./services/deviceSession";
import tngTheme from "./theme/tngTheme";

import { ROLE_MENUS, readWorkspace, workspaceHash } from "./navigation/workspaces";
import WorkspaceBoundary, { WorkspaceLoading } from "./components/workspace/WorkspaceBoundary";
const OklahomaBoxingClubs=lazy(()=>import('./pages/OklahomaBoxingClubs'));
const USABoxingOfficials=lazy(()=>import('./pages/USABoxingOfficials'));
const FightRecap=lazy(()=>import('./pages/FightRecap'));
const ShowControl=lazy(()=>import('./pages/ShowControl'));
const TngRpg=lazy(()=>import('./pages/TngRpg.jsx'));
const TngRpgAdmin=lazy(()=>import('./pages/TngRpgAdmin.jsx'));
const TngNeuroLab=lazy(()=>import('./pages/TngNeuroLab.jsx'));
const TngBoxingGame = lazy(() => import('./pages/TngBoxingGame'));
const MemberPortal = lazy(() => import("./pages/MemberPortal.jsx"));
const MemberActivate = lazy(() => import("./pages/MemberActivate.jsx"));
const ApparelStore = lazy(() => import("./pages/ApparelStore.jsx"));
const ApparelAdmin = lazy(() => import("./pages/ApparelAdmin.jsx"));
const RenewalReminders = lazy(() => import("./pages/RenewalReminders.jsx"));
const SecurityCenter = lazy(() => import("./pages/SecurityCenter"));
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const AIDisplay = lazy(() => import("./pages/AIDisplay.jsx"));
const Members = lazy(() => import("./pages/Members.jsx"));
const Sales = lazy(() => import("./pages/Sales.jsx"));
const SalesRepDashboard = lazy(() => import("./pages/SalesRepDashboard.jsx"));
const JoinPage = lazy(() => import("./pages/JoinPage.jsx"));
const Leads = lazy(() => import("./pages/Leads.jsx"));
const CheckinKiosk = lazy(() => import("./pages/CheckinKiosk.jsx"));
const CheckinKioskAdmin = lazy(() => import("./pages/CheckinKioskAdmin.jsx"));
const EventCheckIn = lazy(() => import('./pages/EventCheckIn.jsx'));
const Products = lazy(() => import("./pages/Products.jsx"));
const DuplicateReview = lazy(() => import("./pages/DuplicateReview.jsx"));
const TNGAcademy = lazy(() => import("./pages/academy/TNGAcademy.jsx"));
const Matchmaker = lazy(() => import("./pages/Matchmaker.jsx"));
const ManagerPortal = lazy(() => import("./pages/ManagerPortal.jsx"));
const AmateurClubPortal = lazy(() => import("./pages/AmateurClubPortal.jsx"));
const PartnershipInterest = lazy(() => import("./pages/PartnershipInterest.jsx"));
const MediaPassRequest = lazy(() => import("./pages/MediaPassRequest.jsx"));
const PublicSellerTickets = lazy(() => import("./pages/PublicSellerTickets.jsx"));
const PublicTicketCheckout = lazy(() => import("./pages/PublicTicketCheckout.jsx"));
const TicketPolicies = lazy(() => import("./pages/TicketPolicies.jsx"));
const FighterActivate = lazy(() => import("./pages/FighterActivate.jsx"));
const FighterPortal = lazy(() => import("./pages/FighterPortal.jsx"));
const FighterPortalVideos = lazy(() => import("./pages/FighterPortalVideos.jsx"));
const EventCalendar = lazy(() => import("./pages/EventCalendar.jsx"));
const TngBoxingEvents = lazy(() => import('./pages/TngBoxingEvents.jsx'));
const PublicFightCalendar = lazy(() => import("./pages/PublicFightCalendar.jsx"));
const FighterRegistration = lazy(() => import("./pages/FighterRegistration.jsx"));
const PublicOfficialAvailability = lazy(() => import('./pages/PublicOfficialAvailability.jsx'));
const AmateurMatchmaker = lazy(() => import('./pages/AmateurMatchmaker.jsx'));
const VenueBookings = lazy(() => import('./pages/VenueBookings.jsx'));
const PublicVenueQuote = lazy(() => import('./pages/PublicVenueQuote.jsx'));
const PublicVenueBooking = lazy(() => import('./pages/PublicVenueBooking.jsx'));
const ChefDashboard = lazy(() => import("./pages/ChefDashboard.jsx"));
const InvestorCenter = lazy(() => import('./pages/InvestorCenter.jsx'));
const PartnerPortal = lazy(() => import("./pages/PartnerPortal.jsx"));
const UserManagement = lazy(() => import("./pages/UserManagement.jsx"));
const QRReferrals = lazy(() => import("./pages/QRReferrals.jsx"));
const NexGenShopping = lazy(() => import("./pages/nexgen/NexGenShopping.jsx"));
const MarketingGrowth = lazy(() => import("./pages/growth/MarketingGrowth.jsx"));
const MarketingCenter = lazy(() => import("./pages/MarketingCenter.jsx"));
const TextInbox = lazy(() => import("./pages/TextInbox.jsx"));
const CallCenter = lazy(() => import("./pages/CallCenter.jsx"));
const SystemOverview = lazy(() => import("./pages/SystemOverview"));

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const theme = tngTheme;

function landingPageForRole(role) {
  if (role === "rep") return "My Sales";
  if (role === "staff") return "Member Check-In";
  if (role === "matchmaker") return "Promoter";
  if (role === "manager") return "Manager Portal";
  if (role === "investor") return "Investor Portal";
  if (role === "sponsor") return "Sponsor Portal";
  if (role === "concessions") return "Chef & Concessions";
  if (["announcer","dj"].includes(role)) return "Announcer & DJ";
  if (role === "event_coordinator") return "Venue & Event Bookings";
  return "Dashboard";
}

function PaymentMessage({ status }) {
  const content = {
    success: {
      title: "Confirming your membership",
      text: "Clover has returned you to TNGOS. Membership activation and the account setup email follow verified payment confirmation. Contact the front desk if you need help.",
      severity: "success",
    },
    cancelled: {
      title: "Payment Cancelled",
      text: "Your checkout was cancelled. You can restart your signup anytime.",
      severity: "warning",
    },
    failed: {
      title: "Payment Failed",
      text: "Something went wrong with the payment. Please try again or contact TNG Boxing.",
      severity: "error",
    },
  }[status];
  if (!content) return null;

  return (
    <Box
      sx={{
        minHeight: "100vh",
        bgcolor: "#09090b",
        display: "grid",
        placeItems: "center",
        p: 2,
      }}
    >
      <Card sx={{ width: "100%", maxWidth: 520, borderRadius: 4 }}>
        <CardContent sx={{ p: { xs: 3, sm: 5 }, textAlign: "center" }}>
          <SportsMmaRoundedIcon color="error" sx={{ fontSize: 58, mb: 1 }} />
          <Typography variant="h4" fontWeight={900} gutterBottom>
            {content.title}
          </Typography>
          <Alert severity={content.severity} sx={{ my: 3, textAlign: "left" }}>
            {content.text}
          </Alert>
          <Button variant="contained" fullWidth onClick={() => (window.location.href = "/")}>
            Go to TNG OS
          </Button>
        </CardContent>
      </Card>
    </Box>
  );
}

function RootEntry() {
  if (/^\/amateur\/club\/?$/.test(window.location.pathname)) return <AmateurClubPortal />;
  if (/^\/rpg(?:\/index\.html)?\/?$/.test(window.location.pathname)||window.location.hash==='#/rpg') return <TngRpg/>;
  if (/^\/officials\/respond\/?$/.test(window.location.pathname)) return <PublicOfficialAvailability/>;
  if (/^\/venue\/quote\/?$/.test(window.location.pathname)) return <PublicVenueQuote/>;
  if (/^\/venue\/book\/?$/.test(window.location.pathname)||window.location.hash==='#/venue-booking') return <PublicVenueBooking/>;
  const phoneTicketEvent=legacyPhoneTicketEvent(window.location);
  if(phoneTicketEvent!==null)return <PublicSellerTickets phoneEventId={phoneTicketEvent}/>;
  const publicSellerCode=ticketSellerFromLocation(window.location);
  if(publicSellerCode!==null)return <PublicSellerTickets sellerCode={publicSellerCode}/>;
  if (["/partners", "/sponsor-vendors"].includes(window.location.pathname.replace(/\/$/, "")) || /^\/events\/\d+\/partners\/?$/.test(window.location.pathname)) return <PartnershipInterest />;
  if (/^\/events\/\d+\/media\/?$/.test(window.location.pathname)) return <MediaPassRequest />;
  if (/^\/(?:kiosk\/checkin|check-in)\/?$/.test(window.location.pathname)) return <CheckinKiosk />;
  const isFighterPreview =
    window.location.pathname === "/fighter/preview";

  const fighterPreviewToken =
    sessionStorage.getItem("fighterPreviewToken");

  if (isFighterPreview && fighterPreviewToken) {
    return (
      <FighterPortal
        previewToken={fighterPreviewToken}
        onLogout={() => {
          sessionStorage.removeItem("fighterPreviewToken");
          window.close();
        }}
      />
    );
  }

  const isMemberPreview =
    window.location.pathname === "/member/preview";

  const memberPreviewToken =
    sessionStorage.getItem("memberPreviewToken");

  if (isMemberPreview && memberPreviewToken) {
    return (
      <MemberPortal
        previewToken={memberPreviewToken}
        onLogout={() => {
          sessionStorage.removeItem("memberPreviewToken");
          window.close();
        }}
      />
    );
  }

  const path = window.location.pathname;
  if (/^\/apparel\/?$/.test(path)) return <ApparelStore/>;

  if (/^\/ticket-(privacy|terms)\/?$/.test(path)) {
    return <TicketPolicies privacy={path.startsWith("/ticket-privacy")} />;
  }

  const isPublicTicketPage =
    /^\/events\/\d+\/tickets\/?$/.test(path);

  const isFighterActivationPage =
    /^\/fighter\/activate\/?$/.test(path);

  if (isFighterActivationPage) {
    return <FighterActivate />;
  }

  if (isPublicTicketPage) {
    return <PublicTicketCheckout />;
  }

  return <App />;
}

function App() {
  const params = new URLSearchParams(window.location.search);
  const paymentStatus = params.get("payment");
  const passwordResetToken = params.get("token");
  const isResetPasswordPage =
    window.location.pathname === "/reset-password" &&
    Boolean(passwordResetToken);
  const [authView, setAuthView] = useState(() => params.get("account") === "setup" ? "forgot" : "login");
  const [resetEmail, setResetEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [authMessage, setAuthMessage] = useState("");
  const [authError, setAuthError] = useState("");
  const [authLoading, setAuthLoading] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [verificationCode, setVerificationCode] = useState("");
  const [mfaRequired, setMfaRequired] = useState(false);
  const [token, setToken] = useState(localStorage.getItem("token") || "");
  const [role, setRole] = useState(localStorage.getItem("role") || "");
  const [userName, setUserName] = useState(localStorage.getItem("name") || "");
  const [page, setPage] = useState(() => readWorkspace(window.location.hash, localStorage.getItem("role"))?.page || landingPageForRole(localStorage.getItem("role") || ""));
  const [navigationTarget, setNavigationTarget] = useState(() => readWorkspace(window.location.hash, localStorage.getItem("role"))?.target || {});
  const [syncing, setSyncing] = useState(false);
  const [syncError, setSyncError] = useState("");
  const [dashboardError, setDashboardError] = useState("");
  const syncInProgress = useRef(false);
  function navigate(next, target = {}) {
    const route = readWorkspace(workspaceHash(next, target), role);
    if (!route) return;
    setPage(route.page); setNavigationTarget(route.target);
    window.location.hash = workspaceHash(route.page, route.target);
  }
  useEffect(() => {
    if (!token || !(ROLE_MENUS[role] || []).length) return;
    const update = () => {
      const route = readWorkspace(window.location.hash, role);
      setPage(route?.page || landingPageForRole(role)); setNavigationTarget(route?.target || {});
    };
    window.addEventListener('hashchange', update);
    return () => window.removeEventListener('hashchange', update);
  }, [token, role]);
  const [dash, setDash] = useState(null);
  const [reps, setReps] = useState([]);
  const [leader, setLeader] = useState([]);
  const [msg, setMsg] = useState("");
  const [qrCodes, setQrCodes] = useState({});
  const [loginLoading, setLoginLoading] = useState(false);
  const [rememberDevice,setRememberDevice]=useState(()=>staySignedIn());

  async function login() {
    setLoginLoading(true);
    setMsg("");

    try {
      const response = await fetch(`${API}/api/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password, code: verificationCode.trim(),remember_device:rememberDevice }),
      });

      const data = await response.json();

      if (response.ok && data.mfa_required) {
        setMfaRequired(true);
        setMsg(data.message);
        return;
      }

      if (!response.ok || !data.token) {
        setMsg(data.detail || "Login failed");
        return;
      }

      const loggedInRole = data.user?.role || "rep";
      const loggedInName = data.user?.name || "";

      localStorage.setItem("token", data.token);
      localStorage.setItem("role", loggedInRole);
      localStorage.setItem("name", loggedInName);

      saveStaySignedIn(rememberDevice);
      setToken(data.token);
      setRole(loggedInRole);
      setUserName(loggedInName);
      const requested = readWorkspace(window.location.hash, loggedInRole);
      const nextPage = requested?.page || landingPageForRole(loggedInRole);
      setPage(nextPage); setNavigationTarget(requested?.target || {});
      if (ROLE_MENUS[loggedInRole]) window.history.replaceState(null, '', window.location.pathname + window.location.search + workspaceHash(nextPage, requested?.target));
      setMsg("");
      setPassword("");
      setVerificationCode("");
      setMfaRequired(false);
    } catch (error) {
      setMsg(error.message || "Login failed");
    } finally {
      setLoginLoading(false);
    }
  }
async function requestPasswordReset() {
  setAuthLoading(true);
  setAuthMessage("");
  setAuthError("");

  try {
    const response = await fetch(`${API}/api/auth/forgot-password`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        email: resetEmail.trim(),
      }),
    });

    const data = await response.json();

    if (!response.ok) {
      setAuthError(
        data.detail || "Unable to send the password reset email."
      );
      return;
    }

    setAuthMessage(
      data.message ||
        "If an account exists for that email, a password reset link has been sent."
    );
  } catch (error) {
    setAuthError(
      error.message || "Unable to send the password reset email."
    );
  } finally {
    setAuthLoading(false);
  }
}

async function submitPasswordReset() {
  setAuthLoading(true);
  setAuthMessage("");
  setAuthError("");

  if (newPassword !== confirmPassword) {
    setAuthError("Passwords do not match.");
    setAuthLoading(false);
    return;
  }

  try {
    const response = await fetch(`${API}/api/auth/reset-password`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        token: resetToken,
        password: newPassword,
        confirm_password: confirmPassword,
      }),
    });

    const data = await response.json();

    if (!response.ok) {
      setAuthError(
        data.detail || "Unable to reset your password."
      );
      return;
    }

    setAuthMessage(
      data.message ||
        "Your password was reset successfully."
    );

    setNewPassword("");
    setConfirmPassword("");

    window.history.replaceState({}, "", "/");

    setTimeout(() => {
      setAuthView("login");
      setAuthMessage("");
      setEmail(resetEmail);
    }, 1500);
  } catch (error) {
    setAuthError(
      error.message || "Unable to reset your password."
    );
  } finally {
    setAuthLoading(false);
  }
}

  async function load() {
    const headers = { Authorization: `Bearer ${localStorage.getItem("token")}` };

    try {
      if (["admin", "staff"].includes(role)) {
        const dashboardResponse = await fetch(`${API}/api/dashboard`, { headers });
        if (dashboardResponse.ok) { setDash(await dashboardResponse.json()); setDashboardError(""); }
        else setDashboardError(dashboardResponse.status === 401 ? "Your session expired. Sign in again." : "Gym metrics could not be refreshed. Any previous figures shown may be out of date.");
      }

      if (role === "admin") {
        const [repsResponse, leaderResponse] = await Promise.all([
          fetch(`${API}/api/reps`, { headers }),
          fetch(`${API}/api/leaderboard`, { headers }),
        ]);

        if (repsResponse.ok) setReps(await repsResponse.json());
        if (leaderResponse.ok) setLeader(await leaderResponse.json());
      }
    } catch (error) {
      setDashboardError("Gym metrics could not be loaded. Check your connection and try again.");
    }
  }

  async function loadQr(repId) {
    const response = await fetch(`${API}/api/reps/${repId}/qr`, {
      headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
    });
    const data = await response.json();

    if (!response.ok) {
      setMsg(data.detail || "Could not load QR code");
      return;
    }

    setQrCodes((old) => ({ ...old, [repId]: data }));
  }

  async function syncTngOS({ refreshAfter = true } = {}) {
    if (role !== "admin" || syncInProgress.current) return;
    if (!window.confirm("Import Clover products, customer profiles and paid sales? New paid memberships may receive account setup emails.")) return;
    syncInProgress.current = true; setSyncing(true); setSyncError("");
    try {
      const response = await fetch(`${API}/api/clover/sync-all`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${localStorage.getItem("token")}`,
        },
      });

      const data = await response.json();

      if (!response.ok) {
        setSyncError(typeof data.detail === "string" ? data.detail : "Clover sync failed. Review the connection and try again.");
        return;
      }

      setMsg(`Clover sync complete: ${data.sales?.synced || 0} sales imported, ${data.customers?.members_created || 0} profiles added, ${data.customers?.members_linked || 0} profiles linked, ${data.customers?.needs_review || 0} contact matches need review.`);

      if (refreshAfter) {
        await load();
      }
    } catch (error) {
      console.error("TNG OS sync failed", error);
      setSyncError("Clover sync could not be completed. Check your connection before retrying.");
    } finally { syncInProgress.current = false; setSyncing(false); }
  }

  function logout() {
    const oldToken=localStorage.getItem('token');
    if(oldToken)fetch(`${API}/api/auth/logout`,{method:'POST',headers:{Authorization:`Bearer ${oldToken}`},keepalive:true}).catch(()=>{});
    const preferences=Object.fromEntries(['tng_display_mode_v1','tng_workspace_preferences_v1','tng_assistant_open','tng_assistant_speak','tng_assistant_wake','tng_remember_device','tng_session_preference_version','tng_checkin_kiosk_device'].map(key=>[key,localStorage.getItem(key)]));
    localStorage.clear();
    for(const [key,value] of Object.entries(preferences))if(value!==null)localStorage.setItem(key,value);
    for(const key of ['fighterPreviewToken','memberPreviewToken'])sessionStorage.removeItem(key);

    setEmail("");
    setPassword("");
    setToken("");
    setRole("");
    setUserName("");
    setPage("Dashboard");
    setDash(null);
    setReps([]);
    setLeader([]);
    setQrCodes({});
    setMsg("");
    syncInProgress.current = false;
    setSyncing(false); setNavigationTarget({}); setSyncError(""); setDashboardError("");
    if (window.location.hash.startsWith('#/')) window.history.replaceState(null, '', window.location.pathname + window.location.search);
  }

  useEffect(() => {
    if (token && ["admin", "staff"].includes(role)) load();
  }, [token, role]);

  useEffect(() => {
    const changed=()=>{setToken(localStorage.getItem('token')||'');setRememberDevice(staySignedIn());};
    const storage=e=>{if(e.key===null||['token','role','name'].includes(e.key)){if(!localStorage.getItem('token')){setToken('');setRole('');setUserName('');setDash(null);setReps([]);setLeader([]);setQrCodes({});}else{changed();setRole(localStorage.getItem('role')||'');setUserName(localStorage.getItem('name')||'');}}};
    window.addEventListener('tng-token-updated',changed);
    window.addEventListener('tng-session-revoked',logout);
    window.addEventListener('storage',storage);
    return()=>{window.removeEventListener('tng-session-revoked',logout);window.removeEventListener('tng-token-updated',changed);window.removeEventListener('storage',storage);};
  },[]);

  useEffect(() => {
    if (!token) return;
    try {
      const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
      const remaining = Number(payload.exp) * 1000 - Date.now();
      if (!Number.isFinite(remaining) || remaining <= 0) {
        logout();
        return;
      }
      if(payload.persistent){
        const check=setInterval(()=>fetch(`${API}/api/me`,{headers:{Authorization:`Bearer ${token}`}}).then(r=>{if((r.status===401||r.status===403)&&localStorage.getItem('token')===token)logout();}).catch(()=>{}),300000);
        return()=>clearInterval(check);
      }
      const expire=()=>{if(localStorage.getItem('token')===token)logout();};
      const timeout = setTimeout(expire, Math.min(remaining,2147483647));
      let retry;
      if(rememberDevice){
        const upgrade=()=>{if(localStorage.getItem('token')===token && staySignedIn())rememberValidSession(token,{api:API});};
        upgrade();retry=setInterval(upgrade,60000);
      }
      return () => {clearTimeout(timeout);clearInterval(retry);};
    } catch {
      logout();
    }
  }, [token, rememberDevice]);

  useEffect(() => {
    if (isResetPasswordPage) {
      setResetToken(passwordResetToken);
      setAuthView("reset");
    }
  }, [isResetPasswordPage, passwordResetToken]);

  if (window.location.pathname === "/member/activate") {
    return <MemberActivate />;
  }

  if (paymentStatus) return <PaymentMessage status={paymentStatus} />;

  if (window.location.pathname === "/fight-calendar") {
    return <PublicFightCalendar />;
  }

  if (params.has("fighter-register")) {
    return <FighterRegistration />;
  }
if (params.has("join")) return <JoinPage />;
if (window.location.pathname === "/register") return <JoinPage />;
  if (!token) {
    return (
      <Box
        sx={{
          minHeight: "100vh",
          bgcolor: "#09090b",
          display: "grid",
          gridTemplateColumns: { xs: "1fr", md: "1.1fr .9fr" },
        }}
      >
        <Box
          sx={{
            display: { xs: "none", md: "flex" },
            flexDirection: "column",
            justifyContent: "space-between",
            p: 6,
            color: "white",
            background: "radial-gradient(circle at 30% 20%, #471015 0, #09090b 48%)",
          }}
        >
          <Typography variant="h4" fontWeight={900}>
            TNG <Box component="span" sx={{ color: "#e31b23" }}>OS</Box>
          </Typography>
          <Box>
            <Typography variant="h2" fontWeight={950} sx={{ maxWidth: 650, lineHeight: 1 }}>
              Run the gym. Build champions.
            </Typography>
            <Typography sx={{ mt: 3, color: "rgba(255,255,255,.7)", maxWidth: 580 }}>
              Members, sales, attendance, staff, Clover, and AI training in one operating system.
            </Typography>
          </Box>
          <Typography variant="body2" sx={{ color: "rgba(255,255,255,.45)" }}>
            Earned Not Given
          </Typography>
        </Box>

        <Box sx={{ display: "grid", placeItems: "center", p: 2 }}>
          <Card sx={{ width: "100%", maxWidth: 440, borderRadius: 4 }}>
            <CardContent sx={{ p: { xs: 3, sm: 5 } }}>
{authView === "login" && (
  <>
    <Typography variant="h4" fontWeight={900}>
      Sign in
    </Typography>

    <Typography color="text.secondary" sx={{ mb: 3 }}>
      Access TNG Boxing operations.
    </Typography>

    <form
      autoComplete="on"
      onSubmit={(event) => {
        event.preventDefault();
        login();
      }}
    >
      <Stack spacing={2}>
        {msg && <Alert severity="error">{msg}</Alert>}

        {authMessage && (
          <Alert severity="success">{authMessage}</Alert>
        )}

        <TextField
          id="tng-login-email"
          name="username"
          label="Email"
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          autoComplete="username"
          fullWidth
          required
          inputProps={{
            spellCheck: false,
            autoCapitalize: "none",
          }}
        />

        <TextField
          id="tng-login-password"
          name="password"
          label="Password"
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          autoComplete="current-password"
          fullWidth
          required
        />

        {mfaRequired && <TextField label="Authenticator or recovery code" value={verificationCode}
          onChange={event => setVerificationCode(event.target.value)} autoComplete="one-time-code" fullWidth required />}
        <label><input type="checkbox" checked={rememberDevice} onChange={e=>{setRememberDevice(e.target.checked);saveStaySignedIn(e.target.checked);}}/> Stay signed in on this trusted device until I log out</label>

        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={loginLoading}
          fullWidth
        >
          {loginLoading ? (
            <CircularProgress size={24} color="inherit" />
          ) : (
            "Login"
          )}
        </Button>

        <Button
          type="button"
          variant="text"
          onClick={() => {
            setResetEmail(email);
            setAuthView("forgot");
            setMsg("");
            setAuthMessage("");
            setAuthError("");
          }}
        >
          First time here or forgot your password?
        </Button>
      </Stack>
    </form>
  </>
)}

{authView === "forgot" && (
  <>
    <Typography variant="h4" fontWeight={900}>
      Set or reset your password
    </Typography>

    <Typography color="text.secondary" sx={{ mb: 3 }}>
      New and existing customers: enter your registered email to securely choose your password.
    </Typography>

    <form
      onSubmit={(event) => {
        event.preventDefault();
        requestPasswordReset();
      }}
    >
      <Stack spacing={2}>
        {authError && (
          <Alert severity="error">{authError}</Alert>
        )}

        {authMessage && (
          <Alert severity="success">{authMessage}</Alert>
        )}

        <TextField
          label="Email"
          type="email"
          value={resetEmail}
          onChange={(event) =>
            setResetEmail(event.target.value)
          }
          autoComplete="email"
          fullWidth
          required
        />

        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={authLoading}
          fullWidth
        >
          {authLoading ? (
            <CircularProgress size={24} color="inherit" />
          ) : (
            "Send Reset Link"
          )}
        </Button>

        <Button
          type="button"
          variant="text"
          onClick={() => {
            setAuthView("login");
            setAuthMessage("");
            setAuthError("");
          }}
        >
          Back to login
        </Button>
      </Stack>
    </form>
  </>
)}

{authView === "reset" && (
  <>
    <Typography variant="h4" fontWeight={900}>
      Choose new password
    </Typography>

    <Typography color="text.secondary" sx={{ mb: 3 }}>
      Use at least 12 characters with uppercase, lowercase,
      a number, and a symbol.
    </Typography>

    <form
      onSubmit={(event) => {
        event.preventDefault();
        submitPasswordReset();
      }}
    >
      <Stack spacing={2}>
        {authError && (
          <Alert severity="error">{authError}</Alert>
        )}

        {authMessage && (
          <Alert severity="success">{authMessage}</Alert>
        )}

        <TextField
          label="New Password"
          type="password"
          value={newPassword}
          onChange={(event) =>
            setNewPassword(event.target.value)
          }
          autoComplete="new-password"
          fullWidth
          required
        />

        <TextField
          label="Confirm Password"
          type="password"
          value={confirmPassword}
          onChange={(event) =>
            setConfirmPassword(event.target.value)
          }
          autoComplete="new-password"
          fullWidth
          required
        />

        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={authLoading}
          fullWidth
        >
          {authLoading ? (
            <CircularProgress size={24} color="inherit" />
          ) : (
            "Reset Password"
          )}
        </Button>
      </Stack>
    </form>
  </>
)}
            </CardContent>
          </Card>
        </Box>
      </Box>
    );
  }

  if (role === "member") {
    return <MemberPortal onLogout={logout} />;
  }

  if (role === "fighter") {
    return <FighterPortal onLogout={logout} />;
  }

if (page === "Member Check-In" && ["admin","staff"].includes(role)) {
  return <CheckinKiosk staffMode onExit={() => navigate(role === 'admin' ? 'Dashboard' : 'Members')} />;
}

if (/^\/check-in\/?$/.test(window.location.pathname) && ["admin", "staff"].includes(role)) {
  return <CheckinKiosk staffMode onExit={() => {window.location.href="/";}} />;
}

return (
    <AppShell
      role={role}
      page={page}
      setPage={navigate}
      userName={userName}
      onRefresh={load}
      onSync={syncTngOS}
      onLogout={logout}
      syncing={syncing}
    >
      {syncError && <Alert severity="error" onClose={() => setSyncError("")} sx={{ mb: 2 }}>{syncError}</Alert>}
      {msg && (
        <Alert severity="info" onClose={() => setMsg("")} sx={{ mb: 2 }}>
          {msg}
        </Alert>
      )}

      {page === "Dashboard" && role !== "rep" && (
        <Dashboard dash={dash} leader={leader} load={load} onNavigate={navigate} userName={userName} error={dashboardError} />
      )}
      {page === "Text Inbox" && ["admin", "staff"].includes(role) && <TextInbox />}
      {page === "Club Inbox" && ["admin","staff"].includes(role) && <TextInbox initialScope="clubs" fixedScope/>}
      {page === "Venue Inbox" && ["admin","staff"].includes(role) && <TextInbox initialScope="venue" fixedScope/>}
      {page === "Officials Inbox" && ["admin", "staff"].includes(role) && <USABoxingOfficials initialView="inbox" onNavigate={navigate}/>}
      {page === "Call Center" && role === "admin" && <CallCenter onNavigate={navigate} />}
      {page === "System Overview" && role === "admin" && <SystemOverview onNavigate={navigate} />}
      {page === "TNG Apparel" && role === "admin" && <ApparelAdmin/>}
      {page === "Renewal Reminders" && role === "admin" && <RenewalReminders/>}
      {page === "Members" && ["admin", "staff"].includes(role) && <Members role={role} initialMemberId={navigationTarget.memberId} onOpenMember={id => navigate("Members", { memberId: id })} onCloseMember={() => navigate("Members")} />}
      {page === "Check-In Kiosk" && ["admin", "staff"].includes(role) && <CheckinKioskAdmin />}

      {page === 'Event Check-In' && ['admin','staff'].includes(role) && <EventCheckIn />}

      {page === "My Sales" && role === "rep" && (
        <SalesRepDashboard />
      )}

      {page === "Sales" && role !== "rep" && <Sales />}
      {page === "Products" && role === "admin" && <Products />}
      {page === "Duplicate Review" && role === "admin" && <DuplicateReview />}
      {page === "Leads" && role !== "rep" && <Leads />}
      {page === "TNGTrainer" && role !== "rep" && <TNGAcademy allowGame={role === "admin"} />}
      {page === "TNG RPG" && role === "admin" && <TngRpgAdmin/>}
      {page === "TNG NeuroLab" && role === "admin" && <TngNeuroLab/>}
      {page === "TNG Boxing Game" && role === "admin" && <TngBoxingGame/>}
      {page === "Promoter" &&
        ["admin", "staff", "matchmaker"].includes(role) && (
          <Matchmaker />
        )}

      {page === "Manager Portal" && role === "manager" && (
        <ManagerPortal />
      )}
      {page === 'Oklahoma Boxing Clubs' && ['admin','staff'].includes(role) && <OklahomaBoxingClubs/>}
      {page === 'USA Boxing Officials' && ['admin','staff'].includes(role) && <USABoxingOfficials onNavigate={navigate}/>}
      {page === 'Fight Recap' && ['admin','staff'].includes(role) && <FightRecap onNavigate={navigate} />}
      {page === "Fight Calendar" && role !== "rep" && <EventCalendar />}
      {page === 'TNG BOXING EVENTS' && ['admin','staff','matchmaker'].includes(role) && <TngBoxingEvents initialEventId={navigationTarget.eventId} initialSection={navigationTarget.eventSection} />}
      {page === "Fighter Portal Videos" && role === "admin" && <FighterPortalVideos />}
      {page === "Amateur Matchmaker" && ["admin","staff","matchmaker"].includes(role) && <AmateurMatchmaker/>}
      {page === "Venue & Event Bookings" && ["admin","event_coordinator"].includes(role) && <VenueBookings role={role} onNavigate={navigate}/>}
      {page === "Chef & Concessions" && ["admin","concessions"].includes(role) && <ChefDashboard/>}
      {((page === "Investor Portal" && role === "investor") || (page === "Sponsor Portal" && role === "sponsor") || (page === "Concessions Portal" && role === "concessions")) && <PartnerPortal/>}
      {page === "Announcer & DJ" && ["admin","staff","announcer","dj"].includes(role) && <ShowControl initialEventId={navigationTarget.eventId}/>}
      {page === "Investor Center" && role === "admin" && <InvestorCenter/>}
      {page === "User Management" && role === "admin" && <UserManagement />}
      {page === "Security Center" && role === "admin" && <SecurityCenter />}
      {page === "QR Referrals" && role !== "rep" && <QRReferrals />}

      {page === "NexGen Nutrition" && role === "admin" && <NexGenShopping admin/>}
      {page === "Marketing and Growth" && ["admin","staff"].includes(role) && <MarketingGrowth/>}

      {page === "Marketing Center" && role === "admin" && (
        <MarketingCenter />
      )}

      {page === "Clover" && role === "admin" && (
        <Card>
          <CardContent sx={{ p: { xs: 2, md: 3 } }}>
            <Typography variant="h5" fontWeight={900}>Clover Integration</Typography><Button variant="contained" sx={{mt:2}} onClick={syncTngOS} disabled={syncing}>{syncing?"Syncing…":"Sync Clover"}</Button>
            <Typography color="text.secondary" sx={{ mt: 1, mb: 2 }}>
              Payment synchronization and webhook configuration.
            </Typography>
            <Typography component="code" sx={{ display: "block", p: 2, bgcolor: "#f4f4f5", borderRadius: 2, overflowWrap: "anywhere" }}>
              {API}/api/clover/webhook
            </Typography>
          </CardContent>
        </Card>
      )}

      {page === "Reports" && role === "admin" && (
        <Card>
          <CardContent sx={{ p: { xs: 2, md: 3 } }}>
            <Typography variant="h5" fontWeight={900} sx={{ mb: 2 }}>Sales Leaderboard</Typography>
            <Stack spacing={1}>
              {Array.isArray(leader) && leader.map((item, index) => (
                <Box
                  key={item.rep_id}
                  sx={{
                    display: "grid",
                    gridTemplateColumns: { xs: "1fr auto", md: "2fr 1fr 1fr 1fr" },
                    gap: 1,
                    p: 1.5,
                    borderRadius: 2,
                    bgcolor: index === 0 ? "#fff4f4" : "#fafafa",
                  }}
                >
                  <Typography fontWeight={850}>#{index + 1} {item.name}</Typography>
                  <Typography>{item.sales} sales</Typography>
                  <Typography sx={{ display: { xs: "none", md: "block" } }}>${Number(item.revenue || 0).toFixed(2)}</Typography>
                  <Typography sx={{ display: { xs: "none", md: "block" } }}>{Number((item.rate || 0) * 100).toFixed(0)}%</Typography>
                </Box>
              ))}
            </Stack>
          </CardContent>
        </Card>
      )}
    </AppShell>
  );
}

const host = window.location.hostname.toLowerCase();
const root = createRoot(document.getElementById("root"));

root.render(
  <ThemeProvider theme={theme}>
    <CssBaseline />
    <WorkspaceBoundary workspace="application"><Suspense fallback={<WorkspaceLoading/>}>{host === "display.tngboxinggym.com" ? <AIDisplay /> : <RootEntry />}</Suspense></WorkspaceBoundary>
  </ThemeProvider>
);

