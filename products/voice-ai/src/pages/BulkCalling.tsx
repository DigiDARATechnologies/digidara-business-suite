import { Ban, CheckCircle2, Clock, Download, Eye, FileSpreadsheet, Files, PhoneCall, PhoneOff, Play, RefreshCw, Rocket, RotateCcw, Sheet, Trash2, UploadCloud, XCircle } from "lucide-react";
import { ChangeEvent, FormEvent, useMemo, useState } from "react";
import toast from "react-hot-toast";
import { useCampaigns } from "../api/campaigns";
import {
  downloadBulkUploadResults,
  useBulkUploads,
  useDeleteBulkUpload,
  useHangupBulkRow,
  useResumeBulkUpload,
  useRunSheet,
  useRunUpload,
  useSheetStatus,
  useStopBulkRow,
  useStopBulkUpload
} from "../api/calls";
import { getErrorMessage } from "../api/client";
import { Empty, Kpi, KpiRow, PageHeader, UxCard } from "../components/ux/Ux";
import "./BulkCalling.css";

// Business-neutral: what the call is about comes from the campaign, so the sample
// no longer carries course columns (they are still read for education leads).
const columns = ["Name", "Phone", "Language", "Status", "Interested In"];

// Placeholder numbers: users must replace them with real, consented numbers before uploading.
const sampleRows = [
  ["Arun Kumar", "+919876543210", "English", "Pending", "Pricing details"],
  ["Priya Ramesh", "9876543211", "Tamil", "Pending", "Product demo"],
  ["Karthik S", "+919876543212", "English", "Pending", ""],
  ["Divya Lakshmi", "9876543213", "Tamil", "Pending", "Call back request"],
  ["Mohammed Faizal", "+919876543214", "English", "Pending", ""],
];

function downloadSampleCsv() {
  const csv = [columns, ...sampleRows].map((row) => row.join(",")).join("\r\n") + "\r\n";
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "bulk_calling_sample.csv";
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

type Source = "sheet" | "upload";

type RowGroup = "pending" | "calling" | "completed" | "failed" | "stopped";
type RowFilter = "all" | RowGroup;

const ROW_GROUPS: { key: RowGroup; label: string }[] = [
  { key: "pending", label: "Pending" },
  { key: "calling", label: "Calling now" },
  { key: "completed", label: "Completed" },
  { key: "failed", label: "Failed" },
  { key: "stopped", label: "Stopped" }
];

const GROUP_BADGE: Record<RowGroup, { text: string; tone: "green" | "amber" | "red" | "blue" | "gray" }> = {
  pending: { text: "pending", tone: "blue" },
  calling: { text: "calling now", tone: "amber" },
  completed: { text: "completed", tone: "green" },
  failed: { text: "failed", tone: "red" },
  stopped: { text: "stopped", tone: "gray" }
};

// Mirrors the backend: anything the dialler has not handled yet is pending.
function rowGroup(status: string): RowGroup {
  const value = (status || "").trim().toLowerCase();
  if (["calling", "ongoing", "initiated", "ringing", "in-progress", "in progress"].includes(value)) return "calling";
  if (value === "completed") return "completed";
  if (["failed", "busy", "no-answer", "no answer", "do_not_call", "do not call"].includes(value)) return "failed";
  if (["cancelled", "canceled"].includes(value)) return "stopped";
  return "pending";
}

const PILL_TONE: Record<RowGroup, string> = { pending: "tone-blue", calling: "tone-amber", completed: "tone-green", failed: "tone-rose", stopped: "plain" };

function badgeText(status: string, group: RowGroup): string {
  const value = (status || "").trim().toLowerCase();
  // Keep the specific reason for failures (busy, no-answer, do not call).
  if (group === "failed" && value && value !== "failed") return value;
  return GROUP_BADGE[group].text;
}

export function BulkCalling() {
  const campaigns = useCampaigns();
  const runSheet = useRunSheet();
  const runUpload = useRunUpload();
  const [source, setSource] = useState<Source>("sheet");
  const [sheetUrl, setSheetUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [campaignId, setCampaignId] = useState("");
  const [triggeredUrl, setTriggeredUrl] = useState("");
  const [lastResult, setLastResult] = useState<{ message: string; count: number } | null>(null);
  const [downloading, setDownloading] = useState(false);

  const uploads = useBulkUploads();
  const deleteUpload = useDeleteBulkUpload();
  const sheetStatus = useSheetStatus(triggeredUrl, Boolean(triggeredUrl));
  const statusRows = sheetStatus.data?.rows || [];
  const busy = runSheet.isPending || runUpload.isPending;
  const isUploadedBatch = triggeredUrl.startsWith("upload:");
  const uploadId = isUploadedBatch ? triggeredUrl.slice("upload:".length) : "";

  const stopRow = useStopBulkRow();
  const stopAll = useStopBulkUpload();
  const resume = useResumeBulkUpload();
  const hangup = useHangupBulkRow();
  const controlBusy = stopRow.isPending || stopAll.isPending || resume.isPending || hangup.isPending;
  const [rowFilter, setRowFilter] = useState<RowFilter>("all");

  const groupedRows = useMemo(
    () => statusRows.map((row) => ({ ...row, group: rowGroup(row.status) })),
    [statusRows]
  );
  const groupCounts = useMemo(() => {
    const counts: Record<RowGroup, number> = { pending: 0, calling: 0, completed: 0, failed: 0, stopped: 0 };
    groupedRows.forEach((row) => { counts[row.group] += 1; });
    return counts;
  }, [groupedRows]);
  const visibleRows = rowFilter === "all" ? groupedRows : groupedRows.filter((row) => row.group === rowFilter);

  async function runControl<T>(action: () => Promise<T>, success: string | ((result: T) => string)) {
    try {
      const result = await action();
      toast.success(typeof success === "function" ? success(result) : success);
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  function stopNumber(row: { row_number: number; phone: string }) {
    runControl(() => stopRow.mutateAsync({ uploadId, row: row.row_number }), `${row.phone} will not be called.`);
  }

  function hangUpNumber(row: { row_number: number; phone: string }) {
    if (!window.confirm(`Hang up the live call to ${row.phone}?`)) return;
    runControl(() => hangup.mutateAsync({ uploadId, row: row.row_number }), "Call ended.");
  }

  function resumeNumber(row: { row_number: number; phone: string }) {
    runControl(() => resume.mutateAsync({ uploadId, row: row.row_number }), `${row.phone} is back in the queue.`);
  }

  function stopRemaining() {
    const count = groupCounts.pending;
    const live = groupCounts.calling ? " The call in progress will finish normally; use Hang up to end it now." : "";
    if (!window.confirm(`Stop the ${count} remaining number(s)? They will not be called.${live}`)) return;
    runControl(() => stopAll.mutateAsync(uploadId), (result) => `Stopped ${result.stopped} number(s).`);
  }

  function resumeAll() {
    runControl(
      () => resume.mutateAsync({ uploadId }),
      (result) => `${result.resumed} number(s) back in the queue${result.started ? "; calling has restarted" : ""}.`
    );
  }

  function viewUpload(url: string) {
    setTriggeredUrl(url);
    setRowFilter("all");
    setTimeout(() => document.getElementById("bulk-progress")?.scrollIntoView({ behavior: "smooth" }), 50);
  }

  async function removeUpload(upload: { upload_id: string; sheet_url: string; filename: string; pending: number }) {
    const warning = upload.pending
      ? `Delete "${upload.filename}"? Its ${upload.pending} not-yet-called number(s) will NOT be called. Call history is kept.`
      : `Delete "${upload.filename}"? Call history is kept.`;
    if (!window.confirm(warning)) return;
    try {
      await deleteUpload.mutateAsync(upload.upload_id);
      if (triggeredUrl === upload.sheet_url) setTriggeredUrl("");
      toast.success("Uploaded file deleted.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function downloadResults(url: string = triggeredUrl) {
    setDownloading(true);
    try {
      await downloadBulkUploadResults(url);
    } catch (error) {
      toast.error(getErrorMessage(error));
    } finally {
      setDownloading(false);
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    setFile(event.target.files?.[0] || null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!campaignId) {
      toast.error("Select a campaign.");
      return;
    }
    try {
      if (source === "sheet") {
        if (!sheetUrl.startsWith("http")) {
          toast.error("Enter a Google Sheet URL.");
          return;
        }
        const result = await runSheet.mutateAsync({ sheet_url: sheetUrl, campaign_id: Number(campaignId) });
        toast.success(result.message);
        setLastResult({ message: result.message, count: result.calls_triggered?.length || 0 });
        setTriggeredUrl(result.sheet_url || sheetUrl);
      } else {
        if (!file) {
          toast.error("Choose a .csv or .xlsx file.");
          return;
        }
        const result = await runUpload.mutateAsync({ file, campaignId: Number(campaignId) });
        toast.success(result.message);
        setLastResult({ message: result.message, count: result.calls_triggered?.length || 0 });
        if (result.sheet_url) setTriggeredUrl(result.sheet_url);
        uploads.refetch();
      }
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  const files = uploads.data || [];
  const totals = files.reduce(
    (t, u) => ({ pending: t.pending + (u.pending || 0), calling: t.calling + (u.in_progress || 0), completed: t.completed + (u.completed || 0), failed: t.failed + (u.failed || 0) }),
    { pending: 0, calling: 0, completed: 0, failed: 0 },
  );
  const activeUpload = files.find((u) => u.sheet_url === triggeredUrl);
  const progressDone = groupedRows.length ? Math.round(((groupCounts.completed + groupCounts.failed + groupCounts.stopped) * 100) / groupedRows.length) : 0;

  return (
    <div className="bulk-page">
      <PageHeader
        title="Bulk Calling"
        subtitle="Call a list of customers one after another from a Google Sheet or an uploaded file."
        actions={
          <>
            <button type="button" className="ux-btn" onClick={downloadSampleCsv}><Download size={16} />Sample CSV</button>
            <a className="ux-btn" href="/samples/bulk_calling_sample.xlsx" download="bulk_calling_sample.xlsx"><FileSpreadsheet size={16} />Sample Excel</a>
          </>
        }
      />

      <KpiRow cols={5}>
        <Kpi icon={Files} tone="violet" label="Files uploaded" value={files.length.toLocaleString("en-IN")} />
        <Kpi icon={Clock} tone="blue" label="Waiting in queue" value={totals.pending.toLocaleString("en-IN")} />
        <Kpi icon={PhoneCall} tone="amber" label="Calling now" value={totals.calling.toLocaleString("en-IN")} />
        <Kpi icon={CheckCircle2} tone="green" label="Completed" value={totals.completed.toLocaleString("en-IN")} />
        <Kpi icon={XCircle} tone="rose" label="Failed" value={totals.failed.toLocaleString("en-IN")} />
      </KpiRow>

      <section className="bulk-start">
        <UxCard title="Start a calling run" icon={Rocket}>
          <form className="bulk-form" onSubmit={submit}>
            <div className="bulk-step">
              <span className="bulk-step-no">1</span>
              <div className="bulk-step-body">
                <b>Choose where the numbers come from</b>
                <div className="ux-tabs" role="tablist" aria-label="Source">
                  <button type="button" role="tab" aria-selected={source === "sheet"} className={source === "sheet" ? "active" : ""} onClick={() => setSource("sheet")}><Sheet size={15} />Google Sheet</button>
                  <button type="button" role="tab" aria-selected={source === "upload"} className={source === "upload" ? "active" : ""} onClick={() => setSource("upload")}><FileSpreadsheet size={15} />Upload file</button>
                </div>
              </div>
            </div>

            <div className="bulk-step">
              <span className="bulk-step-no">2</span>
              <div className="bulk-step-body">
                {source === "sheet" ? (
                  <label className="bulk-field">
                    <b>Google Sheet link</b>
                    <input className="field" value={sheetUrl} onChange={(event) => setSheetUrl(event.target.value)} placeholder="https://docs.google.com/spreadsheets/d/..." />
                    <small>The sheet must be shared so the service account can read it.</small>
                  </label>
                ) : (
                  <label className={`bulk-drop ${file ? "has-file" : ""}`}>
                    <input type="file" accept=".csv,.xlsx,.xlsm" onChange={handleFileChange} />
                    <UploadCloud size={26} />
                    <b>{file ? file.name : "Choose a .csv or .xlsx file"}</b>
                    <small>{file ? `${(file.size / 1024).toFixed(1)} KB · click to change` : "Click to browse your computer"}</small>
                  </label>
                )}
              </div>
            </div>

            <div className="bulk-step">
              <span className="bulk-step-no">3</span>
              <div className="bulk-step-body">
                <label className="bulk-field">
                  <b>Campaign the AI agent will follow</b>
                  <select className="field" value={campaignId} onChange={(event) => setCampaignId(event.target.value)}>
                    <option value="">Select campaign</option>
                    {(campaigns.data || []).map((campaign) => (
                      <option key={campaign.id} value={campaign.id}>{campaign.campaign_name}</option>
                    ))}
                  </select>
                </label>
              </div>
            </div>

            <div className="bulk-submit">
              <button className="ux-btn ux-btn-primary" disabled={busy}><Play size={16} />{busy ? "Starting…" : "Start calling"}</button>
              <small>Numbers are called one after another — each call starts when the previous one ends.</small>
            </div>
          </form>
          {lastResult && (
            <div className="bulk-result" role="status">
              <CheckCircle2 size={18} />
              <span><b>{lastResult.count} call{lastResult.count === 1 ? "" : "s"} triggered</b>{lastResult.message}</span>
            </div>
          )}
        </UxCard>

        <UxCard title="File format" icon={Sheet}>
          <p className="bulk-hint">Your file or sheet needs these columns. Header names like "Phone No" or "Ph No" are recognised automatically.</p>
          <div className="bulk-columns">
            {columns.map((column) => (
              <span key={column}>{column}{column === "Interested In" && <em>optional</em>}</span>
            ))}
          </div>
          <ul className="bulk-notes">
            <li>What the AI talks about comes from the campaign you choose.</li>
            <li>Education leads can also use Investigated Course, Internship or Course and Course Duration.</li>
            <li>Replace the sample numbers with real, consented customer numbers before uploading.</li>
          </ul>
        </UxCard>
      </section>

      <UxCard title="Uploaded files" icon={Files}>
        {uploads.isLoading ? (
          <p className="ux-muted">Loading…</p>
        ) : !files.length ? (
          <Empty icon={UploadCloud} title="No files uploaded yet" text="Files you upload above appear here with their progress." />
        ) : (
          <div className="ux-table-wrap">
            <table className="ux-table bulk-files">
              <thead>
                <tr><th>File</th><th>Uploaded</th><th className="num">Numbers</th><th>Progress</th><th className="center">Actions</th></tr>
              </thead>
              <tbody>
                {files.map((upload) => {
                  const total = upload.total_rows || 0;
                  const pct = (n: number) => (total ? (n * 100) / total : 0);
                  return (
                    <tr key={upload.upload_id} className={triggeredUrl === upload.sheet_url ? "selected" : ""}>
                      <td>
                        <div className="ux-person">
                          <span className="bulk-file-icon"><FileSpreadsheet size={18} /></span>
                          <div><b>{upload.filename}</b><small>{upload.campaign_name || "No campaign"}</small></div>
                        </div>
                      </td>
                      <td className="ux-muted nowrap">{upload.uploaded_at ? new Date(upload.uploaded_at.replace(" ", "T")).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "—"}</td>
                      <td className="num">{total}</td>
                      <td className="bulk-progress-cell">
                        <div className="bulk-bar" aria-hidden="true">
                          <i className="done" style={{ width: `${pct(upload.completed)}%` }} />
                          <i className="fail" style={{ width: `${pct(upload.failed)}%` }} />
                          <i className="live" style={{ width: `${pct(upload.in_progress)}%` }} />
                        </div>
                        <small>
                          {upload.completed} done · {upload.failed} failed · {upload.pending} pending
                          {upload.in_progress ? ` · ${upload.in_progress} calling` : ""}
                          {upload.cancelled ? ` · ${upload.cancelled} stopped` : ""}
                        </small>
                      </td>
                      <td>
                        <div className="bulk-actions">
                          <button type="button" className="ux-btn small" onClick={() => viewUpload(upload.sheet_url)}><Eye size={15} />View</button>
                          <button type="button" className="ux-icon-btn" title="Download results" aria-label={`Download results for ${upload.filename}`} onClick={() => downloadResults(upload.sheet_url)} disabled={downloading}><Download size={16} /></button>
                          <button
                            type="button"
                            className="ux-icon-btn danger"
                            onClick={() => removeUpload(upload)}
                            disabled={deleteUpload.isPending || upload.in_progress > 0}
                            title={upload.in_progress ? "A call from this file is in progress" : "Delete this file"}
                            aria-label={`Delete ${upload.filename}`}
                          >
                            <Trash2 size={16} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </UxCard>

      {triggeredUrl && (
        <section className="ux-card bulk-run" id="bulk-progress">
          <div className="bulk-run-head">
            <div>
              <h2>Calling progress</h2>
              <p>{activeUpload ? `${activeUpload.filename} · ${activeUpload.campaign_name || "No campaign"}` : isUploadedBatch ? "Uploaded file" : "Google Sheet"}</p>
            </div>
            <div className="bulk-run-tools">
              {isUploadedBatch && groupCounts.pending > 0 && (
                <button type="button" className="ux-btn" onClick={stopRemaining} disabled={controlBusy}><Ban size={15} />Stop remaining</button>
              )}
              {isUploadedBatch && groupCounts.stopped > 0 && (
                <button type="button" className="ux-btn" onClick={resumeAll} disabled={controlBusy}><RotateCcw size={15} />Resume stopped ({groupCounts.stopped})</button>
              )}
              {isUploadedBatch && (
                <button type="button" className="ux-btn" onClick={() => downloadResults()} disabled={downloading}><Download size={15} />{downloading ? "Downloading…" : "Results"}</button>
              )}
              <button type="button" className="ux-icon-btn" onClick={() => sheetStatus.refetch()} disabled={sheetStatus.isFetching} title="Refresh now" aria-label="Refresh now">
                <RefreshCw size={16} className={sheetStatus.isFetching ? "animate-spin" : ""} />
              </button>
            </div>
          </div>

          {groupedRows.length > 0 && (
            <div className="bulk-run-meter">
              <div><span>{progressDone}% handled</span><span>{groupCounts.completed} completed · {groupCounts.failed} failed · {groupCounts.pending} waiting</span></div>
              <i><em style={{ width: `${progressDone}%` }} /></i>
            </div>
          )}

          {sheetStatus.isLoading ? (
            <p className="ux-muted">Loading status…</p>
          ) : statusRows.length === 0 ? (
            <Empty icon={Sheet} title="No rows found yet" />
          ) : (
            <>
              <div className="ux-tabs bulk-run-tabs" role="tablist" aria-label="Filter numbers by status">
                <button type="button" role="tab" aria-selected={rowFilter === "all"} className={rowFilter === "all" ? "active" : ""} onClick={() => setRowFilter("all")}>All<span>{groupedRows.length}</span></button>
                {ROW_GROUPS.map((group) => (
                  <button key={group.key} type="button" role="tab" aria-selected={rowFilter === group.key} className={rowFilter === group.key ? "active" : ""} onClick={() => setRowFilter(group.key)}>
                    {group.label}<span>{groupCounts[group.key]}</span>
                  </button>
                ))}
              </div>
              {visibleRows.length === 0 ? (
                <p className="ux-muted">No numbers in this group.</p>
              ) : (
                <div className="ux-table-wrap">
                  <table className="ux-table">
                    <thead>
                      <tr><th className="num">Row</th><th>Customer</th><th>Phone</th><th>Language</th><th>Status</th>{isUploadedBatch && <th className="center">Action</th>}</tr>
                    </thead>
                    <tbody>
                      {visibleRows.map((row) => (
                        <tr key={row.row_number} className={row.group === "calling" ? "selected" : ""}>
                          <td className="num ux-muted">{row.row_number}</td>
                          <td><b>{row.name || "—"}</b></td>
                          <td className="nowrap">{row.phone || "—"}</td>
                          <td className="cap">{row.language || "—"}</td>
                          <td><span className={`ux-pill dot cap ${PILL_TONE[row.group]}`}>{badgeText(row.status, row.group)}</span></td>
                          {isUploadedBatch && (
                            <td className="center">
                              {row.group === "pending" && <button type="button" className="ux-btn small" onClick={() => stopNumber(row)} disabled={controlBusy}><Ban size={14} />Stop</button>}
                              {row.group === "calling" && <button type="button" className="ux-btn small bulk-hangup" onClick={() => hangUpNumber(row)} disabled={controlBusy}><PhoneOff size={14} />Hang up</button>}
                              {row.group === "stopped" && <button type="button" className="ux-btn small" onClick={() => resumeNumber(row)} disabled={controlBusy}><RotateCcw size={14} />Resume</button>}
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </>
          )}
        </section>
      )}
    </div>
  );
}
