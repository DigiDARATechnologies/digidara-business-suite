import {
  IconArrowRight,
  IconBrandInstagram,
  IconBrandWhatsapp,
  IconBolt,
  IconChartBar,
  IconCheck,
  IconCopy,
  IconExternalLink,
  IconMicrophone2,
  IconPhoneCall,
  IconPlugConnected,
  IconRefresh,
  IconRobot,
  IconShieldCheck,
  IconShoppingCart,
  IconUsers,
  IconWaveSine,
  IconWorld,
} from "@tabler/icons-react";
import { useCallback, useEffect, useState } from "react";
import api from "../api/client.js";
import Badge from "../components/UI/Badge.jsx";
import Button from "../components/UI/Button.jsx";
import Toast from "../components/UI/Toast.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import { can } from "../permissions.js";
import { planAllowsFeature } from "../planAccess.js";

const PRODUCTS = {
  "voice-ai": {
    source: "voice_ai",
    label: "Voice AI",
    preview: `${import.meta.env.BASE_URL}assets/product-previews/voice-ai-dashboard.webp`,
    previewAlt: "DigiDARA Voice AI operations dashboard",
    previewNote: "AI calling for campaigns, live conversations, qualified leads and call reporting in one workspace.",
    url: "https://voiceai.digidaraaibusiness.com/settings?section=integrations",
    openLabel: "Open Voice AI integration settings",
    instruction: "In Voice AI, open Profile > Settings > Integrations > DigiDARA CRM, paste the code and select Connect.",
  },
  automation: {
    source: "chatbot",
    label: "Automation",
    preview: `${import.meta.env.BASE_URL}assets/product-previews/automation-dashboard.webp`,
    previewAlt: "DigiDARA multi-channel automation dashboard",
    previewNote: "Automate Website, WhatsApp, Voice AI, Instagram and Facebook conversations from one workspace.",
    url: "https://automation.digidaraaibusiness.com/dashboard?view=crm-connection",
    purchaseUrl: "https://automation.digidaraaibusiness.com/dashboard?view=billing",
    openLabel: "Open Automation CRM connection",
    instruction: "In Automation, open Account > CRM connection, paste the code and select Connect.",
  },
};

export default function ConnectedProducts({ embedded = false }) {
  const { user, subscription, planLoading } = useAuth();
  const [connections, setConnections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState(null);
  const voiceEnabled = !planLoading && planAllowsFeature(subscription, "integrations.voice_ai");
  const mayManage = user?.role === "admin" && can(user, "settings", "update");

  const loadConnections = useCallback(async () => {
    setLoading(true);
    try {
      const { data } = await api.get("/integrations/connections");
      setConnections(data.items || []);
    } catch (error) {
      notifyError(error, "Could not load connected products", setToast);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadConnections(); }, [loadConnections]);

  const voiceConnection = connections.find((item) => item.source_system === PRODUCTS["voice-ai"].source);
  const automationConnection = connections.find((item) => item.source_system === PRODUCTS.automation.source);

  return <div className={`${embedded ? "connected-products-embedded" : "page"} connected-products-page`}>
    <section id="connect-products" className="product-connection-center product-connection-center-first">
      <header>
        <div>{!embedded && <span className="eyebrow">DigiDARA products</span>}{embedded ? <h2>Connected products</h2> : <h1>Connect your workspace</h1>}{!embedded && <p>Open the product you want, purchase a plan when required, then generate a secure code and paste it into that product's CRM connection screen.</p>}</div>
        <Button type="button" variant="ghost" disabled={loading} onClick={loadConnections}><IconRefresh size={17} />{loading ? "Refreshing..." : "Refresh status"}</Button>
      </header>
      {!voiceEnabled && !planLoading && <div className="connected-product-plan-note"><IconBolt size={20} /><span><strong>Voice AI connection is not included in the current CRM plan.</strong> An eligible plan is required to generate its connection code.</span></div>}
      <div className="product-connection-grid">
        <ProductConnectionCard product="voice-ai" connection={voiceConnection} enabled={voiceEnabled} mayManage={mayManage} setToast={setToast} reload={loadConnections} compact={embedded} />
        <div id="connect-automation"><ProductConnectionCard product="automation" connection={automationConnection} enabled mayManage={mayManage} setToast={setToast} reload={loadConnections} compact={embedded} /></div>
      </div>
    </section>

    {!embedded && <>
    <section className="connected-product-hero">
      <div className="connected-product-hero-copy">
        <span className="connected-product-kicker"><IconMicrophone2 size={17} />DigiDARA connected product</span>
        <h1>Meet your Voice AI agent</h1>
        <p>A bilingual AI calling workspace that speaks with customers, runs campaigns, records call outcomes and sends qualified leads back to this CRM.</p>
        <div className="connected-product-actions">
          <a className="btn primary" href="https://voiceai.digidaraaibusiness.com/" target="_blank" rel="noopener noreferrer">Open Voice AI <IconExternalLink size={17} /></a>
          <a className="btn ghost" href="#connect-products">Connect workspace <IconArrowRight size={17} /></a>
        </div>
        <div className="connected-product-trust">
          <span><IconCheck size={16} />English and Tamil</span>
          <span><IconCheck size={16} />Live call operations</span>
          <span><IconCheck size={16} />Tenant-isolated data</span>
        </div>
      </div>
      <VoiceProductPreview />
    </section>

    <section className="connected-product-intro">
      <div>
        <span className="eyebrow">What is Voice AI?</span>
        <h2>Customer conversations handled at scale</h2>
        <p>Voice AI is a separate DigiDARA workspace for outbound and live AI-assisted calls. Your team manages customers, campaigns, live calls, call history and qualification there. The CRM connection lets approved lead information return to the correct company workspace.</p>
      </div>
      <div className="connected-product-feature-grid">
        <article><IconPhoneCall size={23} /><strong>Call operations</strong><span>Run individual or bulk calls and follow live activity.</span></article>
        <article><IconUsers size={23} /><strong>Qualified leads</strong><span>Bring useful customer and qualification outcomes into CRM.</span></article>
        <article><IconWaveSine size={23} /><strong>Bilingual conversations</strong><span>Support natural English and Tamil customer conversations.</span></article>
        <article><IconChartBar size={23} /><strong>Clear reporting</strong><span>Review answered calls, outcomes, conversion and usage.</span></article>
      </div>
    </section>

    <section className="automation-product-showcase">
      <div className="automation-product-copy">
        <span className="automation-product-kicker"><IconBolt size={17} />DigiDARA Automation platform</span>
        <h2>Four customer channels. One AI automation workspace.</h2>
        <p>Build and manage AI agents for your website, WhatsApp, Instagram and Facebook Messenger. Every conversation can capture a lead, classify purchase intent and prepare the next CRM action.</p>
        <div className="automation-channel-list">
          <span><IconWorld size={18} />Website AI Chatbot</span>
          <span><IconBrandWhatsapp size={18} />WhatsApp AI Automation</span>
          <span><IconBrandInstagram size={18} />Instagram AI Automation</span>
          <span><IconRobot size={18} />Messenger AI Automation</span>
        </div>
        <div className="connected-product-actions automation-actions">
          <a className="btn primary" href="https://automation.digidaraaibusiness.com/dashboard" target="_blank" rel="noopener noreferrer">Open Automation <IconExternalLink size={17} /></a>
          <a className="btn purchase-product-button" href={PRODUCTS.automation.purchaseUrl} target="_blank" rel="noopener noreferrer"><IconShoppingCart size={17} />View plans & purchase</a>
          <a className="btn ghost" href="#connect-automation">Connect to CRM <IconArrowRight size={17} /></a>
        </div>
      </div>
      <AutomationProductPreview />
    </section>

    <section className="automation-product-explanation">
      <div>
        <span className="eyebrow">What does Automation do?</span>
        <h2>Turn customer chats into organized CRM leads</h2>
        <p>The Automation platform gives each customer channel its own AI agent. Your team can configure the agent, review conversations, capture contact details, identify hot, warm or cold interest and synchronize approved leads into DigiDARA CRM.</p>
      </div>
      <div className="automation-explanation-grid">
        <article><b>01</b><strong>Configure an agent</strong><span>Set the business information, responses and behavior for each channel.</span></article>
        <article><b>02</b><strong>Collect conversations</strong><span>Website and social-channel agents answer customers and capture useful details.</span></article>
        <article><b>03</b><strong>Qualify leads</strong><span>Review captured leads and purchase-intent classifications in one dashboard.</span></article>
        <article><b>04</b><strong>Sync to CRM</strong><span>Connect once, then use the CRM Leads page to synchronize channel leads.</span></article>
      </div>
    </section>

    <section className="connected-product-flow">
      <header><span className="eyebrow">How the connection works</span><h2>One secure code. Three simple steps.</h2></header>
      <div>
        <article><b>01</b><IconPlugConnected size={22} /><h3>Generate</h3><p>An administrator generates a short-lived, single-use code in this CRM.</p></article>
        <article><b>02</b><IconCopy size={22} /><h3>Paste</h3><p>Paste the code into the matching DigiDARA product workspace and connect it.</p></article>
        <article><b>03</b><IconRefresh size={22} /><h3>Sync</h3><p>Return to CRM Leads and use the product Sync action when leads are ready.</p></article>
      </div>
    </section>

    <section className="connected-product-data">
      <div>
        <span className="eyebrow">What comes into CRM</span>
        <h2>Useful lead context—not an unexplained data dump</h2>
        <ul>
          <li><IconCheck size={18} /><span><strong>Customer identity</strong>Name and available contact information.</span></li>
          <li><IconCheck size={18} /><span><strong>Call outcome</strong>The result captured by the connected Voice AI workspace.</span></li>
          <li><IconCheck size={18} /><span><strong>Qualification context</strong>Information needed by the CRM team for the next action.</span></li>
          <li><IconCheck size={18} /><span><strong>Source tracking</strong>Records remain identifiable as coming from Voice AI.</span></li>
        </ul>
      </div>
      <aside>
        <IconShieldCheck size={28} />
        <h3>Connection safety</h3>
        <p>The connect code is single-use and expires. Only an administrator can generate or disconnect it. Linking does not automatically import every record; lead synchronization is started from the CRM Leads page.</p>
      </aside>
    </section>
    </>}

    <Toast toast={toast} />
  </div>;
}

function VoiceProductPreview() {
  return <div className="voice-product-preview" aria-label="Preview of DigiDARA Voice AI operations">
    <div className="voice-preview-top"><span /><span /><span /><b>Voice Operations</b><em>Live</em></div>
    <div className="voice-preview-body">
      <aside><div className="voice-preview-brand"><IconRobot size={18} />DigiDARA AI</div>{["Overview", "Customers", "Campaigns", "Live Calls", "Call History"].map((item, index) => <span className={index === 0 ? "active" : ""} key={item}>{item}</span>)}</aside>
      <main>
        <div className="voice-preview-heading"><strong>Voice Operations</strong><small>Live workspace metrics</small></div>
        <div className="voice-preview-stats"><span><small>Total calls</small><b>106</b></span><span><small>Answered</small><b>59</b></span><span><small>Qualified</small><b>31</b></span></div>
        <div className="voice-preview-panels"><div><strong>Current activity</strong><div className="voice-preview-wave">{[38, 58, 72, 46, 64, 80, 52, 69, 43, 74, 57, 82, 48, 66, 76, 55, 70, 44].map((height, index) => <i key={index} style={{ height: `${height}%` }} />)}</div></div><div><strong>Language</strong><span className="voice-preview-donut"><b>106</b></span><small>English 45% · Tamil 55%</small></div></div>
      </main>
    </div>
  </div>;
}

function AutomationProductPreview() {
  return <div className="automation-product-preview" aria-label="Preview of the DigiDARA Automation dashboard">
    <aside>
      <div className="automation-preview-logo"><span>DG</span><strong>DigiDARA<small>Automation</small></strong></div>
      <b>Your automations <em>4 agents</em></b>
      <div className="automation-preview-agents">
        <span><IconWorld size={16} /><i><strong>Website AI Chatbot</strong><small>● Live · 1</small></i></span>
        <span><IconBrandWhatsapp size={16} /><i><strong>WhatsApp AI</strong><small>● Live · 1</small></i></span>
        <span><IconBrandInstagram size={16} /><i><strong>Instagram AI</strong><small>● Live · 1</small></i></span>
        <span><IconRobot size={16} /><i><strong>Messenger AI</strong><small>● Live · 1</small></i></span>
      </div>
      <b>Workspace</b>
      <div className="automation-preview-menu"><span className="active">Overview</span><span>Conversations</span><span>Leads</span><span>CRM connection</span></div>
    </aside>
    <main>
      <div className="automation-preview-toolbar"><strong>Overview<small>How your agents are performing</small></strong><span>Unlimited tokens</span></div>
      <div className="automation-preview-summary"><i>∞<small>AI tokens</small></i><div><small>Good afternoon, your team 👋</small><strong>58 conversations, 58 new leads</strong><span>In the last 30 days.</span></div><span className="automation-preview-billing">Manage billing</span></div>
      <div className="automation-preview-metrics">
        <span><small>Conversations</small><strong>58</strong><em>▲ 41%</em></span>
        <span><small>Leads captured</small><strong>58</strong><em>▲ 41%</em></span>
        <span><small>Hot leads</small><strong>41</strong><em>Purchase intent</em></span>
        <span><small>Tokens used</small><strong>800K</strong><em>New this period</em></span>
      </div>
      <div className="automation-preview-bottom"><div><strong>Activity over time</strong><span className="automation-preview-chart">{[18,12,9,13,10,8,15,12,55,20,14,11,17,13,8,16,20,15,12,19,58,16,24,22].map((height,index)=><i key={index} style={{height:`${height}%`}} />)}</span></div><div><strong>Lead pipeline</strong>{[["New","92%"],["Contacted","46%"],["Qualified","28%"],["Won","12%"]].map(([label,width])=><span key={label}><small>{label}</small><i><b style={{width}} /></i></span>)}</div></div>
    </main>
  </div>;
}

function ProductConnectionCard({ product, connection, enabled, mayManage, setToast, reload, compact = false }) {
  const config = PRODUCTS[product];
  const [code, setCode] = useState(null);
  const [busy, setBusy] = useState(false);

  const generate = async () => {
    setBusy(true);
    try {
      const { data } = await api.post(`/integrations/connections/${product}/code`);
      setCode(data);
    } catch (error) {
      notifyError(error, "Could not generate a connect code", setToast);
    } finally {
      setBusy(false);
    }
  };

  const disconnect = async () => {
    if (!window.confirm(`Disconnect ${config.label}? Its leads will stop syncing until you reconnect it.`)) return;
    setBusy(true);
    try {
      await api.delete(`/integrations/connections/${connection.id}`);
      setCode(null);
      await reload();
      setToast({ type: "success", message: `${config.label} disconnected` });
    } catch (error) {
      notifyError(error, "Disconnect failed", setToast);
    } finally {
      setBusy(false);
    }
  };

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code.code);
      setToast({ type: "success", message: "Connect code copied" });
    } catch {
      setToast({ type: "error", message: "Copy failed; select the code and copy it manually" });
    }
  };

  return <article className={`product-connect-card ${connection ? "is-connected" : ""}`}>
    <header><span className="product-connect-icon">{product === "voice-ai" ? <IconMicrophone2 size={24} /> : <IconRobot size={24} />}</span><div><h3>{config.label}</h3>{!compact && <p>{product === "voice-ai" ? "AI calling, campaigns and qualified-lead synchronization." : "Chatbot and channel automation lead synchronization."}</p>}</div><Badge tone={connection ? "teal" : "amber"}>{connection ? "Connected" : "Not connected"}</Badge></header>
    {!connection && <div className="product-card-preview">
      <img src={config.preview} alt={config.previewAlt} loading="lazy" />
      <p><strong>See what you get</strong><span>{config.previewNote}</span></p>
    </div>}
    <div className="product-primary-actions">
      <a className="btn ghost" href={product === "voice-ai" ? "https://voiceai.digidaraaibusiness.com/" : "https://automation.digidaraaibusiness.com/dashboard"} target="_blank" rel="noopener noreferrer">Open {config.label}<IconExternalLink size={16} /></a>
      {product === "automation" && !connection && <a className="btn purchase-product-button" href={config.purchaseUrl} target="_blank" rel="noopener noreferrer"><IconShoppingCart size={16} />View plans & purchase</a>}
    </div>
    {mayManage && enabled && !connection && <div className="product-code-actions product-code-actions-first">
      <Button type="button" disabled={busy} onClick={generate}>{busy ? "Generating..." : code ? "Generate a new code" : "Generate connect code"}</Button>
      {code && <label><span>Single-use connect code</span><div><input readOnly value={code.code} onFocus={(event) => event.target.select()} /><Button type="button" variant="ghost" onClick={copy}><IconCopy size={17} />Copy</Button></div><small>Expires {formatDate(code.expires_at)}. Generate a new code if it expires.</small></label>}
      {code && <a href={config.url} target="_blank" rel="noopener noreferrer">Paste the code in {config.label}<IconExternalLink size={16} /></a>}
    </div>}
    {connection ? <div className="product-connected-details">
      <span><small>Connected workspace</small><strong>{connection.source_tenant_name || `Workspace ${connection.source_tenant_id}`}</strong></span>
      <span><small>Last synchronization</small><strong>{connection.last_sync?.at ? `${formatDate(connection.last_sync.at + "Z")} · ${connection.last_sync.delivered || 0} accepted` : "Not synced yet"}</strong></span>
    </div> : !compact && <ol><li><b>1</b><span>Open the product, purchase a plan when required, and generate the code above.</span></li><li><b>2</b><span>{config.instruction}</span></li><li><b>3</b><span>Return here, refresh status, then open Leads and select the matching Sync action.</span></li></ol>}
    {!enabled && !connection && <p className="product-connect-disabled">An eligible CRM plan is required to connect this product.</p>}
    {mayManage && connection && <div className="product-connect-footer"><span><a href={config.url} target="_blank" rel="noopener noreferrer">Open connection settings <IconExternalLink size={16} /></a></span><Button type="button" variant="ghost" disabled={busy} onClick={disconnect}>{busy ? "Disconnecting..." : "Disconnect"}</Button></div>}
    {!mayManage && <small className="product-admin-note">Only a CRM administrator with Settings permission can connect or disconnect products.</small>}
  </article>;
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function notifyError(error, fallback, setter) {
  setter({ type: "error", message: error?.response?.data?.detail || fallback });
}
