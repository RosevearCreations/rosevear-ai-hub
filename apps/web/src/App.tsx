import { useEffect, useRef, useState } from "react";
import { ConnectionStatus442 } from "./ConnectionStatus442";

import {
  getAuthStatus,
  HUB_AUTH_REQUIRED_EVENT,
  getHealth,
  getHubVersion,
  getOllamaStatus,
  logout,
  type AuthStatus,
  type AuthUser,
  type HealthResponse,
  type OllamaStatusResponse,
} from "./api";
import { AutomationView } from "./AutomationView";
import { AuditView } from "./AuditView";
import { AuthView } from "./AuthView";
import { CameraView } from "./CameraView";
import { CardHelp, CommandPalette, type ShellDensity, type ShellTheme } from "./CommandShell";
import { loadShellTheme, parseShellTheme, saveShellTheme, MASTER_THEME_CHOICES } from "./shellThemePreference";
import "./masterThemes467.css";
import { StandardThemeAcceptancePanel } from "./StandardThemeAcceptancePanel";
import { ThemeAcceptance386Panel } from "./ThemeAcceptance386Panel";
import { Campaign387Panel } from "./Campaign387Panel";
import { SystemWorkspaceGuide } from "./SystemWorkspaceGuide";
import { SystemConsoleRefresh } from "./SystemConsoleRefresh";
import { GlobalSearchHelp } from "./GlobalSearchHelp";
import { OwnerPreferencesPanel } from "./OwnerPreferencesPanel";
import { BackupRecoveryWorkbench } from "./BackupRecoveryWorkbench";
import { SecurityReviewPanel } from "./SecurityReviewPanel";
import { AcceptanceWorkbench444 } from "./AcceptanceWorkbench444";
import { SecurityCustody382 } from "./SecurityCustody382";
import { HubNavIcon } from "./HubNavIcon";
import { BusinessView } from "./BusinessView";
import { FourBusinessWorkspace440 } from "./FourBusinessWorkspace440";
import { ChatView } from "./ChatView";
import { PrivateHelper380 } from "./PrivateHelper380";
import { ConfirmationsView } from "./ConfirmationsView";
import { HomeAssistantView } from "./HomeAssistantView";
import { KnowledgeView } from "./KnowledgeView";
import { WorkshopView } from "./WorkshopView";
import { GroceryPantry378 } from "./GroceryPantry378";
import { FamilyCalendar379 } from "./FamilyCalendar379";
import { BootRecovery381 } from "./BootRecovery381";
import { LocalDiagnosticsPanel } from "./LocalDiagnosticsPanel";
import { PostRebootAcceptancePanel } from "./PostRebootAcceptancePanel";
import { StartupRecoveryConsole } from "./StartupRecoveryConsole";
import { FieldRecoverySummaryPanel } from "./FieldRecoverySummaryPanel";
import { OwnerFieldTrialWorkbench } from "./OwnerFieldTrialWorkbench";
import { WindowsFieldAcceptance228Panel } from "./WindowsFieldAcceptance228Panel";
import { WindowsAppearanceAcceptance236Panel } from "./WindowsAppearanceAcceptance236Panel";
import { WindowsRestart240Panel } from "./WindowsRestart240Panel";
import { WindowsRestart241Panel } from "./WindowsRestart241Panel";
import { WindowsRestart242Panel } from "./WindowsRestart242Panel";
import { VaultArchitectureView } from "./VaultArchitectureView";
import { IntegrationHealthPanel } from "./IntegrationHealthPanel";
import { RestartAppsPanel } from "./RestartAppsPanel";
import { SectionHelp } from "./HelpSystem";
import { MQTTView } from "./MQTTView";
import { PwaInstallPanel } from "./PwaInstallPanel";
import { RemoteAccessPanel } from "./RemoteAccessPanel";
import { ResourceBudgetPanel } from "./ResourceBudgetPanel";
import { ITServiceDesk385Panel } from "./ITServiceDesk385Panel";
import { LocalModelHealthPanel } from "./LocalModelHealthPanel";
import { NotificationsView } from "./NotificationsView";
import { OperationsDashboard } from "./OperationsDashboard";
import { Ql439OwnerReadinessPanel } from "./Ql439OwnerReadinessPanel";
import { Ql440OwnerIssuancePanel } from "./Ql440OwnerIssuancePanel";
import { Ql441OwnerWitnessPanel } from "./Ql441OwnerWitnessPanel";
import { Ql442OwnerShutdownPanel } from "./Ql442OwnerShutdownPanel";
import { Ql443OwnerRenewalPanel } from "./Ql443OwnerRenewalPanel";
import { Ql444OwnerContinuityPanel } from "./Ql444OwnerContinuityPanel";
import { Ql445OwnerStabilityPanel } from "./Ql445OwnerStabilityPanel";
import { Ql446OwnerEscalationPanel } from "./Ql446OwnerEscalationPanel";
import { Ql447OwnerIncidentPanel } from "./Ql447OwnerIncidentPanel";
import { IncidentWorkbench441 } from "./IncidentWorkbench441";
import { Ql448OwnerRemediationPanel } from "./Ql448OwnerRemediationPanel";
import { Ql449OwnerDispositionPanel } from "./Ql449OwnerDispositionPanel";
import { Ql450OwnerStabilityPanel } from "./Ql450OwnerStabilityPanel";
import { Ql451OwnerRenewalPanel } from "./Ql451OwnerRenewalPanel";
import { Ql452OwnerReconciliationPanel } from "./Ql452OwnerReconciliationPanel";
import { Ql453OwnerFollowupPanel } from "./Ql453OwnerFollowupPanel";
import { Ql454OwnerPolicyPanel } from "./Ql454OwnerPolicyPanel";
import { Ql455OwnerMailboxPanel } from "./Ql455OwnerMailboxPanel";
import { ServerShell350Panel } from "./ServerShell350Panel";
import { AcceptanceDashboard361 } from "./AcceptanceDashboard361";
import { ReleaseAcceptancePanel } from "./ReleaseAcceptancePanel";
import { ReleaseObservabilityPanel } from "./ReleaseObservabilityPanel";
import { InstalledHubAdoptionPanel } from "./InstalledHubAdoptionPanel";
import { HubUpdatePanel, HubUpdateRefreshObserver } from "./HubUpdatePanel";
import { ClientRestartControl } from "./ClientRestartControl";
import { WorkspaceQuickAccess } from "./WorkspaceQuickAccess";
import { WorkspaceHistoryControls } from "./WorkspaceHistoryControls";
import { HomeStartGuide } from "./HomeStartGuide";
import { HomeActivitySummary } from "./HomeActivitySummary";
import { WeatherStation384Panel } from "./WeatherStation384Panel";
import { HomeLayoutCustomizer } from "./HomeLayoutCustomizer";
import { hasLocalAiModel } from "./homeStartGuideModel";
import {
  backWorkspaceNavigation, forwardWorkspaceNavigation, newWorkspaceNavigationHistory,
  sanitizeWorkspaceNavigationHistory, visitWorkspaceNavigation,
  type WorkspaceNavigationHistory,
} from "./workspaceNavigationHistory";
import { WindowsFirstActivation246Panel } from "./WindowsFirstActivation246Panel";
import { SecretsView } from "./SecretsView";
import { ToolsView } from "./ToolsView";
import { UsersView } from "./UsersView";

type HealthState =
  | { kind: "loading" }
  | { kind: "online"; data: HealthResponse }
  | { kind: "offline"; message: string };

type OllamaState =
  | { kind: "loading" }
  | { kind: "online"; data: OllamaStatusResponse }
  | { kind: "offline"; message: string };

type AuthState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; status: AuthStatus };

const baseSections = [
  "Home",
  "Chat",
  "Knowledge",
  "Vault",
  "Devices",
  "Cameras",
  "Business",
  "MQTT",
  "Notifications",
  "Groceries",
  "Calendar",
  "Search & Help",
  "System",
] as const;
type Section =
  | (typeof baseSections)[number]
  | "Security Custody"
  | "Boot Recovery"
  | "Assistant"
  | "Automations"
  | "Workshop"
  | "Users"
  | "Tools"
  | "Confirmations"
  | "Audit"
  | "Secrets";

export function App() {
  const [auth, setAuth] = useState<AuthState>({ kind: "loading" });
  const [sessionExpired, setSessionExpired] = useState(false);
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });
  const [ollama, setOllama] = useState<OllamaState>({ kind: "loading" });
  const [navigation, setNavigation] = useState<WorkspaceNavigationHistory<Section>>(
    () => newWorkspaceNavigationHistory<Section>("Home"));
  const [knowledgeQuestion, setKnowledgeQuestion] = useState("");
  const [hubVersion, setHubVersion] = useState<string | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [density, setDensity] = useState<ShellDensity>("comfortable");
  const [appearance, setAppearance] = useState<ShellTheme>(loadShellTheme);
  const [windowsFieldReviewVisited, setWindowsFieldReviewVisited] = useState(false);

  const authenticatedUser = auth.kind === "ready" && auth.status.authenticated ? auth.status.user : null;
  const allowedSections: Section[] = authenticatedUser &&
    (authenticatedUser.role === "owner" || authenticatedUser.role === "administrator")
    ? [...baseSections, "Assistant", "Boot Recovery", "Workshop", "Automations", "Confirmations", "Audit", "Secrets", "Tools", "Users", ...(authenticatedUser.role === "owner" ? ["Security Custody" as const] : [])]
    : authenticatedUser ? [...baseSections] : ["Home"];
  const safeNavigation = sanitizeWorkspaceNavigationHistory(navigation, allowedSections);
  const section = safeNavigation.current;
  const previousSection442 = useRef(section);
  const main442 = useRef<HTMLElement>(null);
  const menu442 = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (previousSection442.current !== section) {
      previousSection442.current = section;
      main442.current?.focus();
    }
  }, [section]);

  function setSection(destination: Section) {
    setNavigation(previous => visitWorkspaceNavigation(previous, destination, allowedSections));
  }

  function historyStep(direction: "back" | "forward") {
    setKnowledgeQuestion("");
    setMobileMenuOpen(false);
    setNavigation(previous => direction === "back"
      ? backWorkspaceNavigation(previous, allowedSections)
      : forwardWorkspaceNavigation(previous, allowedSections));
  }

  function resetNavigation() { setNavigation(newWorkspaceNavigationHistory<Section>("Home")); }

  useEffect(() => setMobileMenuOpen(false), [section]);
  useEffect(() => { saveShellTheme(appearance); }, [appearance]);

  useEffect(() => {
    const controller = new AbortController();
    getAuthStatus(controller.signal)
      .then((status) => setAuth({ kind: "ready", status }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setAuth({
          kind: "error",
          message: error instanceof Error ? error.message : "Backend unavailable",
        });
      });
    return () => controller.abort();
  }, []);

  // An authenticated API can reject a stale session after a backend restart,
  // cookie-origin change, revocation or expiry. Leave the broken application
  // sections and show a clear sign-in path, without changing server data.
  useEffect(() => {
    const onExpired = () => {
      setSessionExpired(true);
      setAuth({
        kind: "ready",
        status: { bootstrap_required: false, authenticated: false, user: null },
      });
      resetNavigation();
      setCommandOpen(false);
    };
    window.addEventListener(HUB_AUTH_REQUIRED_EVENT, onExpired);
    return () => window.removeEventListener(HUB_AUTH_REQUIRED_EVENT, onExpired);
  }, []);

  // Mount the large owner matrix only after System is opened; then preserve its
  // in-memory observations during navigation to actual device and camera screens.
  useEffect(() => {
    if (section === "System" && (authenticatedUser?.role === "owner" || authenticatedUser?.role === "administrator")) {
      setWindowsFieldReviewVisited(true);
    }
  }, [section, authenticatedUser]);

  useEffect(() => {
    if (!authenticatedUser) return;

    const controller = new AbortController();

    getHubVersion(controller.signal)
      .then((result) => setHubVersion(result.version))
      .catch(() => setHubVersion(null));

    getHealth(controller.signal)
      .then((data) => setHealth({ kind: "online", data }))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setHealth({
          kind: "offline",
          message: error instanceof Error ? error.message : "Backend unavailable",
        });
      });

    getOllamaStatus(controller.signal)
      .then((data) => {
        setOllama(
          data.available
            ? { kind: "online", data }
            : { kind: "offline", message: data.message },
        );
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        setOllama({
          kind: "offline",
          message: error instanceof Error ? error.message : "Ollama unavailable",
        });
      });

    return () => controller.abort();
  }, [authenticatedUser]);

  if (auth.kind === "loading") {
    return (
      <main className="auth-shell" data-theme={appearance}>
        <section className="auth-card" role="status">
          <p className="eyebrow">Rosevear AI Hub</p>
          <h1>Checking local account…</h1>
        </section>
      </main>
    );
  }

  if (auth.kind === "error") {
    return (
      <main className="auth-shell" data-theme={appearance}>
        <section className="auth-card">
          <p className="eyebrow">Rosevear AI Hub</p>
          <h1>Backend unavailable</h1>
          <p className="auth-error">{auth.message}</p>
          <RestartAppsPanel />
          <button className="primary-button" type="button" onClick={() => window.location.reload()}>
            Try again
          </button>
        </section>
      </main>
    );
  }

  if (!auth.status.authenticated || !auth.status.user) {
    return (
      <AuthView
          theme={appearance}
          onThemeChange={setAppearance}
          sessionNotice={sessionExpired
            ? "Your Hub session was not accepted. Sign in again to restore protected features. Your saved data has not been changed."
            : undefined}
          status={auth.status}
          onAuthenticated={(user) => {
            setSessionExpired(false);
            resetNavigation();
            setAuth({
              kind: "ready",
              status: { bootstrap_required: false, authenticated: true, user },
            });
          }}
        />
    );
  }

  const user = auth.status.user;
  const canAdminister = user.role === "owner" || user.role === "administrator";
  const sections = allowedSections;

  async function signOut() {
    try {
      await logout();
    } finally {
      resetNavigation();
      setCommandOpen(false);
      setMobileMenuOpen(false);
      setDensity("comfortable");
      // The display theme is not an account secret. Keep the low-glare choice
      // after sign-out so the next local sign-in does not flash a bright theme.
      setWindowsFieldReviewVisited(false);
      setKnowledgeQuestion("");
      setHealth({ kind: "loading" });
      setOllama({ kind: "loading" });
      setAuth({
        kind: "ready",
        status: { bootstrap_required: false, authenticated: false, user: null },
      });
    }
  }

  return (
    <div className="app-shell" data-density={density} data-theme={appearance}>
      {canAdminister && <HubUpdateRefreshObserver />}
      <a className="skip-link" href="#main-content" onClick={event => { event.preventDefault(); main442.current?.focus(); }}>
        Skip to main content
      </a>
      <header className="hub-topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">R</span>
          <div>
            <strong>Rosevear AI Hub</strong>
            <small>Home, AI &amp; operations centre</small>
          </div>
        </div>
        <div className="hub-topbar-detail" aria-label="Hub safeguards">
          <span className="hub-topbar-chip"><span className="hub-chip-dot" /> Local-first</span>
          <a className="hub-topbar-chip hub-topbar-held" href="https://rosevear-comms-hub.devilndovelive.workers.dev/" target="_blank" rel="noopener noreferrer" title="Open the six-app public connection centre; private Windows relay remains OFF">Comms integration · HOLD · open Hub</a>
          <span className="hub-topbar-chip">Private relay · OFF</span>
        </div>
        <nav className="hub-topnav" aria-label="Command shortcuts">
          {(["Home", "Devices", "Cameras", "Business", "System"] as const).map(target =>
            <button type="button" key={target} aria-label={`Jump to ${target} workspace`}
              aria-current={section === target ? "page" : undefined}
              className={section === target ? "hub-topnav-active" : undefined}
              onClick={() => { setSection(target); setKnowledgeQuestion(""); }}>
              <HubNavIcon section={target} /><span>{target}</span>
            </button>)}
        </nav>
        <div className="hub-topbar-account"><span><strong>{user.username}</strong> · {roleLabel(user)}</span>
          <label className="hub-quick-appearance" htmlFor="hub-topbar-theme">Appearance
            <select id="hub-topbar-theme" aria-label="Quick display theme" value={appearance}
              onChange={event => setAppearance(parseShellTheme(event.target.value))}>
              <option value="dark">Dark Mode</option>
              <option value="standard">Standard</option>
              <option value="high-contrast">High contrast</option>
              {MASTER_THEME_CHOICES.filter(item => item.id !== "high-contrast").map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
            </select>
          </label>
          <button type="button" className="hub-theme-toggle"
            aria-pressed={appearance === "dark"}
            aria-label={appearance === "dark" ? "Switch to Midnight Blue theme" : "Switch to Dark Mode"}
            onClick={() => setAppearance(appearance === "dark" ? "standard" : "dark")}>
            <span aria-hidden="true">☾</span>
            <span>{appearance === "dark" ? "Dark on" : "Dark Mode"}</span>
          </button>
          {canAdminister && <button type="button" className="hub-update-top-button"
            onClick={() => setSection("System")}>Update Hub</button>}
          <ClientRestartControl />
          <button type="button" onClick={() => void signOut()}>Sign out</button></div>
      </header>
      <aside className="sidebar" onKeyDown={event => {
        if (mobileMenuOpen && event.key === "Escape") {
          event.preventDefault(); setMobileMenuOpen(false); menu442.current?.focus();
        }
      }}>
        <div className="sidebar-topline">
          <strong className="hub-nav-caption">Workspaces</strong>
          <button ref={menu442} className="mobile-nav-toggle" type="button" aria-controls="hub-primary-nav"
            aria-expanded={mobileMenuOpen} onClick={() => setMobileMenuOpen(value => !value)}>
            {mobileMenuOpen ? "Close menu" : "Open menu"}
          </button>
        </div>

        <nav id="hub-primary-nav" aria-label="Primary navigation" className={mobileMenuOpen ? "nav-expanded" : ""}>
          <ul>
            {sections.map((item) => (
              <li key={item}>
                <button
                  className={item === section ? "nav-item active" : "nav-item"}
                  type="button"
                  aria-current={item === section ? "page" : undefined}
                  onClick={() => {
                    setKnowledgeQuestion("");
                    setSection(item);
                    setMobileMenuOpen(false);
                    if (item === section) main442.current?.focus();
                  }}
                >
                  <HubNavIcon section={item} /><span>{item}</span>
                </button>
              </li>
            ))}
          </ul>
        </nav>

        <WorkspaceQuickAccess key={user.id} userId={user.id} sections={sections} current={section}
          onNavigate={(target) => {
            setKnowledgeQuestion("");
            setSection(target as Section);
            setMobileMenuOpen(false);
          }} />

        <div className="shell-utilities">
          <button className="shell-find-button" type="button" onClick={() => setCommandOpen(true)}>
            Find screen <kbd>Ctrl K</kbd>
          </button>
          <fieldset className="shell-preferences">
            <legend>Interface density</legend>
            {(["comfortable", "compact"] as const).map(value => (
              <button type="button" key={value} aria-pressed={density === value}
                onClick={() => setDensity(value)}>{value === "comfortable" ? "Comfortable" : "Compact"}</button>
            ))}
          </fieldset>
          <fieldset className="shell-preferences">
            <legend>Display theme</legend>
            {(["dark", "standard", "high-contrast"] as const).map(value => (
              <button type="button" key={value} aria-pressed={appearance === value}
                onClick={() => setAppearance(value)}>{value === "dark" ? "Dark Mode" : value === "standard" ? "Standard" : "High contrast"}</button>
            ))}
          </fieldset>
          <CardHelp title="Interface controls">Change appearance here, in the top bar, or at sign-in. Dark Mode uses a softer near-black background and is the default to reduce glare; Standard is midnight-blue and High contrast is a brighter high-contrast alternative. The selected theme is remembered on this browser, including after sign-out, without storing credentials. Owners can also save named display views in System. Find screen only navigates authorized modules and cannot control devices.</CardHelp>
        </div>

        <PwaInstallPanel />
        <p className="hub-sidebar-note">Workspace settings are local to this session. No system connection starts from navigation.</p>
      </aside>

      <main ref={main442} id="main-content" className="content" tabIndex={-1} aria-label={section + " workspace"}>
        <ConnectionStatus442 />
        <div className="shell-breadcrumb" aria-label="Current workspace">
          <span>Rosevear AI Hub</span><span aria-hidden="true">/</span><strong>{section}</strong>
          <button type="button" onClick={() => setCommandOpen(true)}>Jump to another screen</button>
        </div>
        <WorkspaceHistoryControls history={safeNavigation} allowed={sections}
          onBack={() => historyStep("back")} onForward={() => historyStep("forward")}
          onHome={() => { setKnowledgeQuestion(""); setSection("Home"); }} />
        <div className="hub-hero" aria-label="Rosevear AI Hub workspace banner">
          <p className="eyebrow">Rosevear operations / {section}</p>
          <strong>Our private command centre</strong>
          <p>One place for our home, AI, cameras, workshop and connected businesses.</p>
          <span className="hub-hero-guard">Source connections: DISCONNECTED / HOLD</span>
        </div>
        <SectionHelp section={section} />
        {section === "System" && <header className="page-header">
          <div>
            <p className="eyebrow">{hubVersion ? `Version ${hubVersion}` : "System"}</p>
            <h1>System</h1>
            <p className="lede">Local health and secure tailnet access.</p>
          </div>
          <SystemHealth health={health} />
        </header>}
        {section === "System" && user.role === "owner" && <AcceptanceWorkbench444 key={user.id} />}
        {section === "System" && canAdminister && (
          <details className="hub-historical-checks">
            <summary>QL-439 protected original-host readiness (read-only)</summary>
            <p>Historical signed evidence requires an independently verified, authorized source.
              An owner-only source endpoint is available but no live evidence source is enrolled.
              This view does not prove live receiver OFF or authorize activation.</p>
            <Ql439OwnerReadinessPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-440 fresh original-host ceremony authority (read-only)</summary>
            <p>Only a separately signed original-host issuance may authorize a future
              challenge. This view cannot start a receiver or issue any authority.</p>
            <Ql440OwnerIssuancePanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-441 independently witnessed receiver ON Go/No-Go (read-only)</summary>
            <p>Signed ON observations require separate owner approval and fresh
              independent shutdown verification. HOLD does not prove present OFF.</p>
            <Ql441OwnerWitnessPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-442 signed receiver OFF and lease closeout (read-only)</summary>
            <p>Original-host and independent OFF evidence remains separate from live
              state, CONNECTED or activation. Expired leases remain exceptions.</p>
            <Ql442OwnerShutdownPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-443 protected OFF custody admission and three-Master renewal (read-only)</summary>
            <p>Signed historical evidence does not prove present physical OFF.
              Expired leases remain open exceptions, and connection remains HOLD.</p>
            <Ql443OwnerRenewalPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-444 independently signed OFF watch and incident evidence closure (read-only)</summary>
            <p>Two independent OFF samples and signed owner decisions are required.
              Historical evidence never proves live receiver OFF or CONNECTED.</p>
            <Ql444OwnerContinuityPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-445 post-closure signed OFF stability and ON recurrence (read-only)</summary>
            <p>Historical signed OFF and ON observations are not a present physical
              receiver state; recurrence requires three-Master and dual-owner review.</p>
            <Ql445OwnerStabilityPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-446 three-horizon recurrence escalation and incident reopening (read-only)</summary>
            <p>Signed OFF history cannot establish current receiver state.
              Signed ON or disagreement is an incident case; connection remains HOLD.</p>
            <Ql446OwnerEscalationPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-447 signed original-host isolation and three-Master incident follow-up (read-only)</summary>
            <p>Incident remains OPEN/HOLD. Historical signed isolation cannot prove current physical OFF.</p>
            <Ql447OwnerIncidentPanel />
            <IncidentWorkbench441 key={user.id} />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-448 signed corrective remediation and independent long-horizon review (read-only)</summary>
            <p>Incident remains OPEN/HOLD; even signed historical OFF cannot establish current physical state.</p>
            <Ql448OwnerRemediationPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-449 signed anchored OFF and owner disposition review (read-only)</summary>
            <p>Original incident OPEN/HOLD; historical evidence is not current OFF or closure authority.</p>
            <Ql449OwnerDispositionPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-450 signed post-disposition stability and independent closure boundary (read-only)</summary>
            <p>Incident OPEN/HOLD. Historical signed OFF samples cannot authorize closure or current physical OFF.</p>
            <Ql450OwnerStabilityPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-451 original-host recurrence response and independently anchored OFF renewal (read-only)</summary>
            <p>Signed historical review cannot close the incident or prove present receiver OFF.</p>
            <Ql451OwnerRenewalPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-452 protected renewal reconciliation and original OFF exception follow-up (read-only)</summary>
            <p>Reconciled signed history cannot prove present OFF, activation or closure.</p>
            <Ql452OwnerReconciliationPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-453 signed original-host exception follow-up, OFF readback expiry and three-Master drift (read-only)</summary>
            <p>Expiry escalation and security-tier linkage do not prove physical OFF or live app connectivity.</p>
            <Ql453OwnerFollowupPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-454 canonical six-tier policy and scoped seven-app resource matrix (read-only)</summary>
            <p>Source-only role policy. Tenant RLS, issuers, runtime federation and physical receiver OFF remain unverified.</p>
            <Ql454OwnerPolicyPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && (
          <details className="hub-historical-checks">
            <summary>QL-455 durable signed seven-app inbox, outbox and ACK readiness (read-only)</summary>
            <Ql455OwnerMailboxPanel />
          </details>
        )}
        {section === "System" && user.role === "owner" && <AcceptanceDashboard361 />}
        {section === "System" && user.role === "owner" && <ServerShell350Panel />}
        {section === "System" && canAdminister && <HubUpdatePanel />}
        {section === "System" && canAdminister && <WindowsFirstActivation246Panel />}
        {section === "System" && <HubVitalCards health={health} ollama={ollama} />}
        {section === "System" && <SystemWorkspaceGuide backend={health.kind} ollama={ollama.kind}
          models={ollama.kind === "online" ? ollama.data.model_count : null} canAdminister={canAdminister} />}
        {section === "System" && canAdminister && <SystemConsoleRefresh onNavigate={(target) => setSection(target as Section)} />}
        {/* Preserve on-device owner observations when navigating to a real module; no background probing. */}
        {canAdminister && (section === "System" || windowsFieldReviewVisited) && <div hidden={section !== "System"}>
          <details className="hub-historical-checks">
            <summary>Historical Windows owner worksheets (optional reference)</summary>
            <p>These Build 228–242 appearance and supervised-restart worksheets are not prerequisites for ordinary Hub use or source release. Open them only when reviewing that earlier field evidence or preparing an actual Windows reboot; genuine backup, startup-task and VM checks still apply to a real reboot.</p>
            <WindowsFieldAcceptance228Panel appearance={appearance} onNavigate={(target) => setSection(target as Section)} />
            <WindowsAppearanceAcceptance236Panel theme={appearance}
              onNavigate={(target) => setSection(target)} />
            <WindowsRestart240Panel />
            <WindowsRestart241Panel />
            <WindowsRestart242Panel />
          </details>
        </div>}
        {/* Keep the supervised trial mounted while reviewing linked modules; it only stores session data and never polls. */}
        {canAdminister && <div id="hub-system-owner-review" hidden={section !== "System"}>
          <OwnerFieldTrialWorkbench active={section === "System"} onNavigate={(target) => setSection(target as Section)} />
        </div>}
        {/* Keep the owner visual findings mounted while opening each real destination screen. */}
        {canAdminister && <div hidden={section !== "System"}>
          <details className="hub-historical-checks">
            <summary>Historical Build 200 theme acceptance and findings (optional reference)</summary>
            <p>These original theme-review findings remain available, but their historical Under Review label is not a current source-release or ordinary Home-use prerequisite. New appearance issues should be recorded against the current installed version.</p>
            <StandardThemeAcceptancePanel role={user.role as "owner" | "administrator"}
              appearance={appearance} density={density} onNavigate={target => setSection(target)} />
          </details>
        </div>}
        {section === "Search & Help" ? (
          <GlobalSearchHelp allowedSections={sections} canAdminister={canAdminister}
            onNavigate={target => setSection(target as Section)} />
        ) : section === "Assistant" ? (
          <PrivateHelper380 />
        ) : section === "Security Custody" ? (
          <SecurityCustody382 />
        ) : section === "Boot Recovery" ? (
          <BootRecovery381 />
        ) : section === "Chat" ? (
          <ChatView onAskWithCitations={(question) => {
            setKnowledgeQuestion(question);
            setSection("Knowledge");
          }} />
        ) : section === "Knowledge" ? (
          <KnowledgeView currentUser={user} initialQuestion={knowledgeQuestion} />
        ) : section === "Vault" ? (
          <VaultArchitectureView />
        ) : section === "Workshop" ? (
          <WorkshopView key={user.id + ":" + user.role} role={user.role} />
        ) : section === "Devices" ? (
          <HomeAssistantView currentUser={user} />
        ) : section === "Cameras" ? (
          <CameraView currentUser={user} />
        ) : section === "Business" ? (
          <>
            {user.role === "owner" && <FourBusinessWorkspace440 key={user.id} onHub={() => setSection("System")} />}
            <BusinessView key={user.id + ":" + user.role} />
          </>
        ) : section === "MQTT" ? (
          <MQTTView currentUser={user} />
        ) : section === "Calendar" ? (
          <FamilyCalendar379 role={user.role} currentUserId={user.id} />
        ) : section === "Groceries" ? (
          <GroceryPantry378 role={user.role} />
        ) : section === "Notifications" ? (
          <NotificationsView currentUser={user} />
        ) : section === "Automations" ? (
          <AutomationView />
        ) : section === "Confirmations" ? (
          <ConfirmationsView />
        ) : section === "Audit" ? (
          <AuditView />
        ) : section === "Secrets" ? (
          <SecretsView />
        ) : section === "Tools" ? (
          <ToolsView key={user.id + ":" + user.role} role={user.role} />
        ) : section === "Users" ? (
          <UsersView currentUser={user} />
        ) : section === "System" ? (
          <>
            {canAdminister && <div id="hub-system-diagnostics"><LocalDiagnosticsPanel onNavigate={(target) => setSection(target as Section)} /></div>}
            {canAdminister && <PostRebootAcceptancePanel onNavigate={(target) => setSection(target as Section)} />}
            {canAdminister && <StartupRecoveryConsole onNavigate={(target) => setSection(target as Section)} />}
            {canAdminister && <FieldRecoverySummaryPanel onNavigate={(target) => setSection(target as Section)} />}
            {canAdminister && <div id="hub-system-release"><ReleaseAcceptancePanel onNavigate={(target) => setSection(target as Section)} /></div>}
            {canAdminister && <ReleaseObservabilityPanel />}
            {canAdminister && <InstalledHubAdoptionPanel key={String(user.id)} />}
            {canAdminister && <div id="hub-system-connection"><IntegrationHealthPanel ownerId={String(user.id)} /></div>}
            {canAdminister && <RestartAppsPanel />}
            <div id="hub-system-remote"><RemoteAccessPanel /></div>
            {user.role === "owner" && <ITServiceDesk385Panel />}
            {user.role === "owner" && <ThemeAcceptance386Panel activeTheme={appearance} onApplyTheme={setAppearance} />}
            {user.role === "owner" && <Campaign387Panel onNavigate={(target) => setSection(target as Section)} />}
            {canAdminister && <div id="hub-system-resources"><ResourceBudgetPanel /><LocalModelHealthPanel /></div>}
            {canAdminister && <BackupRecoveryWorkbench />}
            {canAdminister && <SecurityReviewPanel />}
            {canAdminister && <OwnerPreferencesPanel ownerId={user.id} density={density} theme={appearance}
              onApply={(view) => { setDensity(view.density); setAppearance(view.theme); setSection(view.startSection); }} />}
          </>
        ) : (
          <HomeView
            version={hubVersion}
            role={user.role}
            accountId={user.id}
            allowedSections={sections}
            onNavigate={(target) => setSection(target as Section)}
            health={health}
            ollama={ollama}
            onOpenChat={() => setSection("Chat")}
            onOpenKnowledge={() => setSection("Knowledge")}
            onOpenDevices={() => setSection("Devices")}
            onOpenCameras={() => setSection("Cameras")}
            onOpenMQTT={() => setSection("MQTT")}
            onOpenNotifications={() => setSection("Notifications")}
          />
        )}
      </main>
      <CommandPalette open={commandOpen} current={section} sections={sections}
        onOpen={() => setCommandOpen(true)} onClose={() => setCommandOpen(false)}
        onChoose={(target) => { setKnowledgeQuestion(""); setSection(target as Section); setMobileMenuOpen(false); }} />
    </div>
  );
}

function roleLabel(user: AuthUser): string {
  if (user.role === "owner") return "Owner";
  if (user.role === "administrator") return "Administrator";
  if (user.role === "household_user") return "Household user";
  return "Read only";
}

function HomeView({
  version,
  role,
  accountId,
  allowedSections,
  onNavigate,
  health,
  ollama,
  onOpenChat,
  onOpenKnowledge,
  onOpenDevices,
  onOpenCameras,
  onOpenMQTT,
  onOpenNotifications,
}: {
  version: string | null;
  role: AuthUser["role"];
  accountId: number;
  allowedSections: readonly Section[];
  onNavigate: (target: string) => void;
  health: HealthState;
  ollama: OllamaState;
  onOpenChat: () => void;
  onOpenKnowledge: () => void;
  onOpenDevices: () => void;
  onOpenCameras: () => void;
  onOpenMQTT: () => void;
  onOpenNotifications: () => void;
}) {
  return (
    <>
      <header className="page-header">
        <div>
          <p className="eyebrow">{version ? `Version ${version}` : "Rosevear AI Hub"}</p>
          <h1>Home</h1>
          <p className="lede">
            One private interface for AI, household systems, workshop knowledge,
            cameras, and business integrations.
          </p>
        </div>
        <SystemHealth health={health} />
      </header>

      <HubVitalCards health={health} ollama={ollama} />
      {role === "owner" && <WeatherStation384Panel />}

      <HomeActivitySummary key={`alert-review-${accountId}`} accountId={accountId} role={role} allowed={allowedSections} onNavigate={onNavigate}
        health={{
          backend: health.kind,
          localAi: ollama.kind,
          modelCount: ollama.kind === "online" ? ollama.data.model_count : null,
        }} />

      <HomeLayoutCustomizer key={accountId} accountId={accountId} role={role} widgets={{
        guide: <HomeStartGuide status={{
          role,
          backend: health.kind,
          localAi: ollama.kind,
          modelCount: ollama.kind === "online" ? ollama.data.model_count : null,
        }} allowed={allowedSections} onNavigate={onNavigate} />,
        operations: <OperationsDashboard role={role} onNavigate={onNavigate} />,
        shortcuts: <section className="dashboard-grid" aria-label="Local AI and knowledge shortcuts">
          <article className="panel">
            <CardHelp title="Local AI status">Ollama is a local model service. An available API reading does not prove any Windows startup task or model inference succeeded.</CardHelp>
            <h2>Local AI</h2>
            <OllamaHealth ollama={ollama} />
            <p>Local chat uses the configured models and profiles.</p>
            <button type="button" disabled={ollama.kind !== "online" || !hasLocalAiModel(ollama.data.model_count)}
              onClick={onOpenChat}>Open chat</button>
            {(ollama.kind !== "online" || !hasLocalAiModel(ollama.data.model_count)) &&
              <small>Chat is not ready; review the local AI guidance above first.</small>}
          </article>
          <article className="panel">
            <CardHelp title="Knowledge collections">Open Knowledge to search our local collections and inspect citations. This navigation does not upload files or use external providers.</CardHelp>
            <h2>Knowledge</h2>
            <p>Explore local collections and grounded sources.</p>
            <button type="button" onClick={onOpenKnowledge}>Open knowledge</button>
          </article>
        </section>,
      }} />
    </>
  );
}

function HubVitalCards({ health, ollama }: { health: HealthState; ollama: OllamaState }) {
  const backend = health.kind === "loading" ? "Checking" : health.kind === "online" ? "Online" : "Offline";
  const localAi = ollama.kind === "loading" ? "Checking" : ollama.kind === "online" ? "Available" : "Not detected";
  return <section className="hub-vital-grid" aria-label="Rosevear AI Hub source status cards">
    <article className="hub-vital hub-vital-cyan"><span className="hub-vital-mark">01</span><div><small>Local backend</small><strong>{backend}</strong><span>Live Hub health check</span></div></article>
    <article className="hub-vital hub-vital-purple"><span className="hub-vital-mark">02</span><div><small>Local AI</small><strong>{localAi}</strong><span>Ollama service status</span></div></article>
    <article className="hub-vital hub-vital-amber"><span className="hub-vital-mark">03</span><div><small>Comms connection</small><strong>HOLD</strong><span>Independent proof pending</span></div></article>
    <article className="hub-vital hub-vital-green"><span className="hub-vital-mark">04</span><div><small>Private relay</small><strong>OFF</strong><span>Installation not authorized</span></div></article>
  </section>;
}

function OllamaHealth({ ollama }: { ollama: OllamaState }) {
  if (ollama.kind === "loading") {
    return <p className="runtime-status">Checking Ollama…</p>;
  }

  if (ollama.kind === "offline") {
    return (
      <div className="runtime-status" role="status">
        <strong>Ollama not detected</strong>
        <span>{ollama.message}</span>
        <small>Install or start Ollama to enable local AI.</small>
      </div>
    );
  }

  return (
    <div className="runtime-status" role="status">
      <strong>Ollama online</strong>
      <span>
        Version {ollama.data.version ?? "unknown"} · {ollama.data.model_count} local model
        {ollama.data.model_count === 1 ? "" : "s"}
      </span>
      {ollama.data.model_count === 0 ? (
        <small>Runtime is ready; no local models are installed yet.</small>
      ) : (
        <small>Local streaming chat is available.</small>
      )}
    </div>
  );
}

function SystemHealth({ health }: { health: HealthState }) {
  if (health.kind === "loading") {
    return (
      <div className="health-card" role="status" aria-live="polite">
        <span className="status-dot pending" aria-hidden="true" />
        Checking backend…
      </div>
    );
  }

  if (health.kind === "offline") {
    return (
      <div className="health-card" role="status" aria-live="polite">
        <span className="status-dot offline" aria-hidden="true" />
        <span>
          Backend offline
          <small>{health.message}</small>
        </span>
      </div>
    );
  }

  return (
    <div className="health-card" role="status" aria-live="polite">
      <span className="status-dot online" aria-hidden="true" />
      <span>
        Backend online
        <small>{health.data.environment}</small>
      </span>
    </div>
  );
}
