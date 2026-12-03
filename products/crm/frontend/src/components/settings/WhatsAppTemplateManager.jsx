import { useEffect, useMemo, useState } from "react";
import { IconAlertTriangle, IconBrandWhatsapp, IconCheck, IconChevronRight, IconPhotoPlus, IconRefresh, IconSearch, IconSend, IconTemplate } from "@tabler/icons-react";
import api from "../../api/client";
import Badge from "../UI/Badge.jsx";
import Button from "../UI/Button.jsx";
import ContextHelp from "../UI/ContextHelp.jsx";

const GROUP_ICONS = { lead_enquiries: "01", tasks_appointments: "02", ai_followups: "03", authentication: "04", service_updates: "05" };
const STATUS_LABELS = { NOT_SUBMITTED: "Not submitted", SUBMITTING: "Submitting", PENDING: "Pending review", APPROVED: "Approved", REJECTED: "Rejected", PAUSED: "Paused", DISABLED: "Disabled", IN_APPEAL: "In appeal", STALE: "Not found in Meta" };
const STATUS_TONES = { APPROVED: "teal", REJECTED: "red", DISABLED: "red", PAUSED: "amber", PENDING: "amber", SUBMITTING: "purple" };

function variableCount(body) {
  return Math.max(0, ...[...String(body || "").matchAll(/{{\s*(\d+)\s*}}/g)].map((match) => Number(match[1])));
}

function renderPreview(body, samples = []) {
  return String(body || "").replace(/{{\s*(\d+)\s*}}/g, (_, number) => samples[Number(number) - 1] || `{{${number}}}`);
}

function statusLabel(status) {
  return STATUS_LABELS[String(status || "").toUpperCase()] || status || "Not submitted";
}

export default function WhatsAppTemplateManager({ compact = false, onSubmitted }) {
  const [data, setData] = useState({ library: [], groups: [], templates: [], triggers: {}, trigger_definitions: [], configuration: {} });
  const [view, setView] = useState("library");
  // Settings opens on the operational AI follow-up templates first. Campaigns
  // keep the broader library view because authentication templates are hidden
  // there and users may be creating any eligible campaign message.
  const [group, setGroup] = useState(compact ? "all" : "ai_followups");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState(null);
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState(null);

  const load = async () => {
    try {
      const { data: response } = await api.get("/whatsapp-templates");
      setData(response);
    } catch (error) {
      setNotice({ type: "error", text: error.response?.data?.message || "Could not load WhatsApp templates" });
    }
  };
  useEffect(() => { load(); }, []);

  const submittedByBlueprint = useMemo(() => Object.fromEntries(data.templates.filter((item) => item.blueprint_key).map((item) => [item.blueprint_key, item])), [data.templates]);
  const library = useMemo(() => data.library.filter((item) => (!compact || item.category !== "AUTHENTICATION") && (group === "all" || item.group === group) && `${item.title} ${item.body}`.toLowerCase().includes(query.toLowerCase())), [data.library, group, query, compact]);
  const metaTemplates = useMemo(() => data.templates.filter((item) => (!compact || item.is_campaign_eligible) && `${item.name} ${item.body_text || ""}`.toLowerCase().includes(query.toLowerCase())), [data.templates, query, compact]);

  const openBlueprint = (item) => {
    const prior = submittedByBlueprint[item.key];
    const samples = [...(prior?.sample_values || item.samples || [])];
    setSelected({ ...item, prior });
    setDraft({
      blueprint_key: item.key, name: prior?.name || `digidara_${item.key}`, language: prior?.language || "en",
      category: item.category, body: item.body, sample_values: samples,
      header_type: prior?.header_type === "IMAGE" ? "IMAGE" : "NONE", sample_media_handle: prior?.sample_media_handle || "",
      sample_media_filename: prior?.sample_media_filename || "", footer: prior?.footer_text || "", buttons: prior?.buttons || [],
    });
  };

  const openCustom = () => {
    setSelected({ key: null, title: "Create campaign template", group: "custom", category: "MARKETING", body: "Hi {{1}}, " });
    setDraft({ name: "", language: "en", category: "MARKETING", body: "Hi {{1}}, ", sample_values: ["Priya"], header_type: "NONE", footer: "", buttons: [] });
  };

  const updateBody = (body) => {
    const count = variableCount(body);
    setDraft((old) => ({ ...old, body, sample_values: Array.from({ length: count }, (_, index) => old.sample_values[index] || "") }));
  };

  const uploadSample = async (file) => {
    if (!file) return;
    setBusy("media");
    try {
      const form = new FormData(); form.append("file", file);
      const { data: media } = await api.post("/whatsapp-templates/sample-media", form);
      setDraft((old) => ({ ...old, sample_media_handle: media.handle, sample_media_filename: media.filename }));
      setNotice({ type: "success", text: "Sample image uploaded for Meta review" });
    } catch (error) { setNotice({ type: "error", text: error.response?.data?.message || "Could not upload sample image" }); }
    finally { setBusy(""); }
  };

  const submit = async () => {
    setBusy("submit"); setNotice(null);
    try {
      const { data: saved } = await api.post("/whatsapp-templates/submit", draft);
      setNotice({ type: "success", text: `${saved.name} was submitted to Meta. Approval is controlled by Meta.` });
      await load(); onSubmitted?.(saved); setSelected(null); setDraft(null); setView("meta");
    } catch (error) { setNotice({ type: "error", text: error.response?.data?.message || "Template submission failed" }); }
    finally { setBusy(""); }
  };

  const sync = async () => {
    setBusy("sync"); setNotice(null);
    try { await api.post("/whatsapp-templates/sync"); await load(); setView("meta"); setNotice({ type: "success", text: "Template statuses synchronized with Meta" }); }
    catch (error) { setNotice({ type: "error", text: error.response?.data?.message || "Could not synchronize Meta" }); }
    finally { setBusy(""); }
  };

  const saveTrigger = async (definition, patch) => {
    const current = data.triggers[definition.key] || {};
    setBusy(`trigger-${definition.key}`);
    try {
      const { data: saved } = await api.put(`/whatsapp-templates/triggers/${definition.key}`, { enabled: current.enabled || false, template_id: current.template_id || null, ...patch });
      setData((old) => ({ ...old, triggers: { ...old.triggers, [definition.key]: saved } }));
    } catch (error) { setNotice({ type: "error", text: error.response?.data?.message || "Could not save trigger" }); }
    finally { setBusy(""); }
  };

  const eligibleForTrigger = (key) => data.templates.filter((item) => item.status === "APPROVED" && (key === "login_otp" ? item.category === "AUTHENTICATION" : item.category !== "AUTHENTICATION"));

  return <div className={`wa-template-manager ${compact ? "compact" : ""}`}>
    <div className="wa-template-toolbar">
      <div><span className="eyebrow"><IconBrandWhatsapp size={15} />WhatsApp Business</span><div className="heading-with-help"><h3>{compact ? "Create or select a Meta template" : "Message templates"}</h3><ContextHelp label="Why use WhatsApp templates?" align="right">Templates are reusable messages reviewed by Meta. Use them for campaigns and automatic notifications when WhatsApp requires an approved business message.</ContextHelp></div><p>Start from a ready-made message or create your own campaign template. Meta reviews every submission.</p></div>
      <div><Button variant="ghost" disabled={busy === "sync"} onClick={sync}><IconRefresh size={16} />{busy === "sync" ? "Syncing…" : "Sync Meta"}</Button>{compact && <Button onClick={openCustom}><IconTemplate size={16} />Create new template</Button>}</div>
    </div>
    {!data.configuration?.configured && <div className="wa-template-warning"><IconAlertTriangle size={18} /><span><strong>Finish WhatsApp setup first</strong><small>Add the WABA ID, Phone Number ID and access token under Company & Integrations.</small></span></div>}
    {notice && <div className={`wa-template-notice ${notice.type}`}>{notice.type === "success" ? <IconCheck size={17} /> : <IconAlertTriangle size={17} />}<span>{notice.text}</span></div>}
    <div className="wa-template-tabs" role="tablist">
      <button role="tab" data-help="Ready-made templates — Start with tested message examples, customize the required values and submit the selected template to Meta for review." aria-selected={view === "library"} className={view === "library" ? "active" : ""} onClick={() => setView("library")}>Ready-made templates <b>{data.library.length}</b></button>
      <button role="tab" data-help="Your Meta templates — View templates submitted from this CRM or synchronized from Meta, including their approval or rejection status." aria-selected={view === "meta"} className={view === "meta" ? "active" : ""} onClick={() => setView("meta")}>Your Meta templates <b>{data.templates.length}</b></button>
      {!compact && <button role="tab" data-help="Automatic messages — Connect an approved template to a CRM event so the correct WhatsApp message can be sent without composing it each time." aria-selected={view === "triggers"} className={view === "triggers" ? "active" : ""} onClick={() => setView("triggers")}>Automatic messages <b>{Object.values(data.triggers).filter((item) => item.enabled).length}</b></button>}
    </div>

    {view !== "triggers" && <div className="wa-template-search"><IconSearch size={17} /><input aria-label="Search templates" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search templates" />{!compact && view === "library" && <Button variant="ghost" onClick={openCustom}>Create your own</Button>}</div>}
    {view === "library" && <>
      <div className="wa-template-categories">{data.groups.filter((item) => !compact || item.key !== "authentication").map((item) => <button className={group === item.key ? "active" : ""} onClick={() => setGroup(item.key)} key={item.key}>{item.label}</button>)}</div>
      <div className="wa-template-card-grid">{library.map((item) => { const submitted = submittedByBlueprint[item.key]; return <button className="wa-template-card" onClick={() => openBlueprint(item)} key={item.key}>
        <div className="wa-template-card-head"><span className="wa-template-number">{GROUP_ICONS[item.group]}</span><Badge tone={submitted ? STATUS_TONES[submitted.status] : "purple"}>{submitted ? statusLabel(submitted.status) : "Ready to submit"}</Badge></div>
        <strong>{item.title}</strong><p>{item.body}</p><footer><span>{item.category === "MARKETING" ? "Marketing" : item.category === "AUTHENTICATION" ? "Authentication" : "Utility"}</span><IconChevronRight size={17} /></footer>
      </button>; })}</div>
    </>}
    {view === "meta" && <div className="wa-meta-template-list">{metaTemplates.map((item) => <article key={item.id} className="wa-meta-template-row">
      <div className="wa-meta-template-main"><IconTemplate size={20} /><span><strong>{item.name}</strong><small>{item.category} · {item.language} · {item.source === "meta" ? "Created in Meta" : item.source === "custom" ? "Created in Lead Campaigns" : "DigiDARA library"}</small></span></div>
      <p>{item.body_text || (item.category === "AUTHENTICATION" ? "Secure one-time code template" : "No body preview returned by Meta")}</p>
      <Badge tone={STATUS_TONES[item.status]}>{statusLabel(item.status)}</Badge>
      {item.rejection_reason && <div className="wa-rejection"><strong>Why Meta rejected it</strong><span>{item.rejection_reason}</span><button onClick={() => { const blueprint = data.library.find((entry) => entry.key === item.blueprint_key); if (blueprint) openBlueprint(blueprint); else { openCustom(); setDraft((old) => ({ ...old, name: item.name, language: item.language, category: item.category, body: item.body_text, sample_values: item.sample_values || [] })); } }}>Revise and resubmit</button></div>}
    </article>)}{!metaTemplates.length && <div className="wa-template-empty"><IconTemplate size={28} /><strong>No Meta templates yet</strong><span>Submit a ready-made template or sync templates already created in Meta.</span></div>}</div>}
    {view === "triggers" && <div className="wa-trigger-list">{data.trigger_definitions.map((definition) => { const current = data.triggers[definition.key] || {}; const choices = eligibleForTrigger(definition.key); return <section key={definition.key}>
      <div><strong>{definition.label}</strong><p>{definition.description}</p></div>
      <label><span>Approved template</span><select value={current.template_id || ""} onChange={(event) => saveTrigger(definition, { template_id: Number(event.target.value) || null, enabled: false })}><option value="">Not configured</option>{choices.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <label className={`wa-trigger-toggle ${current.enabled ? "on" : ""}`}><input type="checkbox" disabled={!current.template_id || busy === `trigger-${definition.key}`} checked={Boolean(current.enabled)} onChange={(event) => saveTrigger(definition, { enabled: event.target.checked })} /><span>{current.enabled ? "Enabled" : current.template_id ? "Disabled" : "Not configured"}</span></label>
    </section>; })}</div>}

    {selected && draft && <div className="wa-template-drawer-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) { setSelected(null); setDraft(null); } }}><aside className="wa-template-drawer" role="dialog" aria-modal="true" aria-label={`Configure ${selected.title}`}>
      <header><div><span>{selected.key ? "Ready-made template" : "Custom campaign template"}</span><h3>{selected.title}</h3><p>Proposed category: <strong>{draft.category}</strong>. Meta makes the final classification decision.</p></div><button aria-label="Close template" onClick={() => { setSelected(null); setDraft(null); }}>×</button></header>
      <div className="wa-template-config-grid"><div className="wa-template-form">
        <label><span>Template name</span><input value={draft.name} disabled={Boolean(selected.key)} onChange={(event) => setDraft({ ...draft, name: event.target.value.toLowerCase().replace(/[^a-z0-9_]/g, "_") })} placeholder="october_course_offer" /><small>Lowercase letters, numbers and underscores only.</small></label>
        {!selected.key && <label><span>Category</span><select value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })}><option value="MARKETING">Marketing</option><option value="UTILITY">Utility</option></select><small>Promotional or re-engagement messages must use Marketing.</small></label>}
        <label><span>Language</span><select value={draft.language} onChange={(event) => setDraft({ ...draft, language: event.target.value })}><option value="en">English</option><option value="en_US">English (US)</option><option value="en_GB">English (UK)</option></select></label>
        <label><span>Message body</span><textarea rows="6" disabled={Boolean(selected.key)} value={draft.body} onChange={(event) => updateBody(event.target.value)} /><small>Use numbered variables in order: {"{{1}}"}, {"{{2}}"}, {"{{3}}"}.</small></label>
        {draft.sample_values.map((value, index) => <label key={index}><span>Example for {`{{${index + 1}}}`}</span><input value={value} onChange={(event) => setDraft({ ...draft, sample_values: draft.sample_values.map((item, itemIndex) => itemIndex === index ? event.target.value : item) })} placeholder="Required for Meta review" /></label>)}
        {draft.category !== "AUTHENTICATION" && <label><span>Header field</span><select aria-label="Header field type" value={draft.header_type} onChange={(event) => setDraft({ ...draft, header_type: event.target.value })}><option value="NONE">No header</option><option value="IMAGE">Image header</option></select><small>Choose Image header to show a banner above the message. Meta requires a sample image for review.</small></label>}
        {draft.header_type === "IMAGE" && <label className="wa-sample-upload"><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => uploadSample(event.target.files?.[0])} /><IconPhotoPlus size={20} /><span><strong>{draft.sample_media_filename || "Upload sample image"}</strong><small>{busy === "media" ? "Uploading…" : "Used only for Meta review, not campaign sends"}</small></span></label>}
        {draft.category !== "AUTHENTICATION" && <label><span>Footer <small>Optional</small></span><input maxLength="60" value={draft.footer} onChange={(event) => setDraft({ ...draft, footer: event.target.value })} /></label>}
        {!selected.key && draft.category !== "AUTHENTICATION" && <div className="wa-button-editor"><div><span>Buttons <small>Optional</small></span><button type="button" disabled={draft.buttons.length >= 3} onClick={() => setDraft({ ...draft, buttons: [...draft.buttons, { type: "QUICK_REPLY", text: "Reply" }] })}>+ Add button</button></div>{draft.buttons.map((button, index) => <div className="wa-button-row" key={index}><select aria-label={`Button ${index + 1} type`} value={button.type} onChange={(event) => setDraft({ ...draft, buttons: draft.buttons.map((item, itemIndex) => itemIndex === index ? { type: event.target.value, text: item.text } : item) })}><option value="QUICK_REPLY">Quick reply</option><option value="URL">Website</option><option value="PHONE_NUMBER">Phone call</option></select><input aria-label={`Button ${index + 1} label`} maxLength="25" value={button.text} onChange={(event) => setDraft({ ...draft, buttons: draft.buttons.map((item, itemIndex) => itemIndex === index ? { ...item, text: event.target.value } : item) })} placeholder="Button label" />{button.type === "URL" && <input aria-label={`Button ${index + 1} URL`} value={button.url || ""} onChange={(event) => setDraft({ ...draft, buttons: draft.buttons.map((item, itemIndex) => itemIndex === index ? { ...item, url: event.target.value } : item) })} placeholder="https://example.com" />}{button.type === "PHONE_NUMBER" && <input aria-label={`Button ${index + 1} phone`} value={button.phone_number || ""} onChange={(event) => setDraft({ ...draft, buttons: draft.buttons.map((item, itemIndex) => itemIndex === index ? { ...item, phone_number: event.target.value } : item) })} placeholder="+919876543210" />}<button type="button" aria-label={`Remove button ${index + 1}`} onClick={() => setDraft({ ...draft, buttons: draft.buttons.filter((_, itemIndex) => itemIndex !== index) })}>Remove</button></div>)}</div>}
      </div><div className="wa-phone-preview"><div className="wa-phone-top"><IconBrandWhatsapp size={19} /><span><strong>Your business</strong><small>WhatsApp Business</small></span></div><div className="wa-phone-body"><div className="wa-message-bubble">{draft.header_type === "IMAGE" && <div className="wa-preview-image">Sample image</div>}<p>{draft.category === "AUTHENTICATION" ? "123456 is your verification code." : renderPreview(draft.body, draft.sample_values)}</p>{draft.footer && <small>{draft.footer}</small>}<time>11:42 ✓✓</time>{draft.buttons.map((button, index) => <button type="button" className="wa-preview-button" key={index}>{button.text || "Button"}</button>)}</div></div><div className="wa-preview-note"><strong>Preview only</strong><span>Meta may classify or format the final template differently.</span></div></div></div>
      {selected.prior?.rejection_reason && <div className="wa-template-warning"><IconAlertTriangle size={18} /><span><strong>Revise before resubmitting</strong><small>{selected.prior.rejection_reason}</small></span></div>}
      <footer><Button variant="ghost" onClick={() => { setSelected(null); setDraft(null); }}>Cancel</Button><Button disabled={busy === "submit" || !data.configuration?.configured || !draft.name || draft.sample_values.some((value) => !value.trim()) || (draft.header_type === "IMAGE" && !draft.sample_media_handle)} onClick={submit}><IconSend size={16} />{busy === "submit" ? "Submitting…" : selected.prior?.status === "REJECTED" ? "Revise & resubmit" : "Submit to Meta"}</Button></footer>
    </aside></div>}
  </div>;
}
