import { Ban, Download, Eye, FileSpreadsheet, PhoneOff, RefreshCw, RotateCcw, Sheet, Trash2, UploadCloud } from "lucide-react";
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
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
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

  return (
    <>
      <div className="page-head">
        <div>
          <h1 className="text-2xl font-extrabold">Bulk Calling</h1>
          <p className="text-sm text-slate-500">Launch queued calls from a Google Sheet or an uploaded file.</p>
        </div>
      </div>
      <section className="bulk-grid">
        <Card>
          <div className="source-toggle" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={source === "sheet"}
              className={source === "sheet" ? "active" : ""}
              onClick={() => setSource("sheet")}
            >
              <Sheet size={15} /> Google Sheet URL
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={source === "upload"}
              className={source === "upload" ? "active" : ""}
              onClick={() => setSource("upload")}
            >
              <FileSpreadsheet size={15} /> Upload file
            </button>
          </div>
          <form className="space-y-4" onSubmit={submit}>
            {source === "sheet" ? (
              <label>
                <span className="label">Google Sheet URL</span>
                <input className="field" value={sheetUrl} onChange={(event) => setSheetUrl(event.target.value)} placeholder="https://docs.google.com/spreadsheets/d/..." />
              </label>
            ) : (
              <label>
                <span className="label">Lead list (.csv or .xlsx)</span>
                <input className="field" type="file" accept=".csv,.xlsx,.xlsm" onChange={handleFileChange} />
                {file && <span className="upload-filename">{file.name}</span>}
              </label>
            )}
            <label>
              <span className="label">Campaign</span>
              <select className="field" value={campaignId} onChange={(event) => setCampaignId(event.target.value)}>
                <option value="">Select campaign</option>
                {(campaigns.data || []).map((campaign) => (
                  <option key={campaign.id} value={campaign.id}>{campaign.campaign_name}</option>
                ))}
              </select>
            </label>
            <Button disabled={busy}>
              <UploadCloud size={16} />
              {busy ? "Starting…" : source === "sheet" ? "Run sheet" : "Run upload"}
            </Button>
          </form>
          {lastResult && (
            <div className="mt-6 table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Result</th>
                    <th>Value</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>Message</td>
                    <td>{lastResult.message}</td>
                  </tr>
                  <tr>
                    <td>Calls triggered</td>
                    <td>{lastResult.count}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          )}
        </Card>
        <Card>
          <div className="mb-4 flex items-center gap-3">
            <div className="rounded-lg bg-indigo-50 p-3 text-indigo-600">
              <Sheet size={20} />
            </div>
            <h2 className="text-lg font-bold">Expected columns</h2>
          </div>
          <div className="sheet-columns">
            {columns.map((column) => (
              <span key={column} className="rounded-lg bg-slate-50 px-3 py-2 font-semibold">{column}</span>
            ))}
          </div>
          <p className="upload-hint">Same column recognition applies to uploaded files as to Google Sheets — header names like "Phone No" or "Ph No" are matched automatically either way. What the AI calls about comes from the campaign; "Interested In" is optional. Education leads can still use Investigated Course, Internship or Course and Course Duration.</p>
          <div className="sample-downloads">
            <Button type="button" variant="secondary" onClick={downloadSampleCsv}>
              <Download size={16} /> Sample CSV
            </Button>
            <a className="btn btn-secondary" href="/samples/bulk_calling_sample.xlsx" download="bulk_calling_sample.xlsx">
              <FileSpreadsheet size={16} /> Sample Excel
            </a>
          </div>
          <p className="upload-hint">Replace the sample phone numbers with real customer numbers before running an upload.</p>
        </Card>
      </section>
      <section className="mt-6">
        <Card>
          <h2 className="mb-4 text-lg font-bold">Uploaded files</h2>
          {uploads.isLoading ? (
            <p className="text-sm text-slate-500">Loading…</p>
          ) : !(uploads.data || []).length ? (
            <p className="text-sm text-slate-500">No files uploaded yet. Files you upload above appear here.</p>
          ) : (
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>File</th>
                    <th>Campaign</th>
                    <th>Uploaded</th>
                    <th>Numbers</th>
                    <th>Progress</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {(uploads.data || []).map((upload) => (
                    <tr key={upload.upload_id} className={triggeredUrl === upload.sheet_url ? "row-active" : ""}>
                      <td>{upload.filename}</td>
                      <td>{upload.campaign_name || "—"}</td>
                      <td>{upload.uploaded_at ? new Date(upload.uploaded_at.replace(" ", "T")).toLocaleString() : "—"}</td>
                      <td>{upload.total_rows}</td>
                      <td className="text-xs">
                        {upload.completed} done · {upload.failed} failed · {upload.pending} pending
                        {upload.in_progress ? ` · ${upload.in_progress} calling` : ""}
                        {upload.cancelled ? ` · ${upload.cancelled} stopped` : ""}
                      </td>
                      <td>
                        <div className="flex items-center gap-1">
                          <Button type="button" variant="ghost" onClick={() => viewUpload(upload.sheet_url)}>
                            <Eye size={14} /> View
                          </Button>
                          <Button type="button" variant="ghost" onClick={() => downloadResults(upload.sheet_url)} disabled={downloading}>
                            <Download size={14} /> Results
                          </Button>
                          <Button
                            type="button"
                            variant="ghost"
                            onClick={() => removeUpload(upload)}
                            disabled={deleteUpload.isPending || upload.in_progress > 0}
                            title={upload.in_progress ? "A call from this file is in progress" : "Delete this file"}
                          >
                            <Trash2 size={14} /> Delete
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </section>
      {triggeredUrl && (
        <section className="mt-6" id="bulk-progress">
          <Card>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-bold">Campaign progress</h2>
              <div className="flex flex-wrap items-center gap-2">
                {isUploadedBatch && groupCounts.pending > 0 && (
                  <Button type="button" variant="secondary" onClick={stopRemaining} disabled={controlBusy}>
                    <Ban size={14} /> Stop remaining calls
                  </Button>
                )}
                {isUploadedBatch && groupCounts.stopped > 0 && (
                  <Button type="button" variant="ghost" onClick={resumeAll} disabled={controlBusy}>
                    <RotateCcw size={14} /> Resume stopped ({groupCounts.stopped})
                  </Button>
                )}
                {isUploadedBatch && (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => downloadResults()}
                    disabled={downloading}
                  >
                    <Download size={14} />
                    {downloading ? "Downloading…" : "Download results"}
                  </Button>
                )}
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => sheetStatus.refetch()}
                  disabled={sheetStatus.isFetching}
                >
                  <RefreshCw size={14} className={sheetStatus.isFetching ? "animate-spin" : ""} />
                  Refresh now
                </Button>
              </div>
            </div>
            {sheetStatus.isLoading ? (
              <p className="text-sm text-slate-500">Loading status…</p>
            ) : statusRows.length === 0 ? (
              <p className="text-sm text-slate-500">No rows found yet.</p>
            ) : (
              <>
                <div className="row-filters" role="tablist" aria-label="Filter numbers by status">
                  <button
                    type="button"
                    role="tab"
                    aria-selected={rowFilter === "all"}
                    className={rowFilter === "all" ? "active" : ""}
                    onClick={() => setRowFilter("all")}
                  >
                    All <span>{groupedRows.length}</span>
                  </button>
                  {ROW_GROUPS.map((group) => (
                    <button
                      key={group.key}
                      type="button"
                      role="tab"
                      aria-selected={rowFilter === group.key}
                      className={`${rowFilter === group.key ? "active" : ""} chip-${group.key}`}
                      onClick={() => setRowFilter(group.key)}
                    >
                      {group.label} <span>{groupCounts[group.key]}</span>
                    </button>
                  ))}
                </div>
                {visibleRows.length === 0 ? (
                  <p className="text-sm text-slate-500">No numbers in this group.</p>
                ) : (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th>Row</th>
                          <th>Name</th>
                          <th>Phone</th>
                          <th>Language</th>
                          <th>Status</th>
                          {isUploadedBatch && <th>Action</th>}
                        </tr>
                      </thead>
                      <tbody>
                        {visibleRows.map((row) => (
                          <tr key={row.row_number} className={row.group === "calling" ? "row-active" : ""}>
                            <td>{row.row_number}</td>
                            <td>{row.name || "—"}</td>
                            <td>{row.phone || "—"}</td>
                            <td>{row.language || "—"}</td>
                            <td>
                              <Badge tone={GROUP_BADGE[row.group].tone}>{badgeText(row.status, row.group)}</Badge>
                            </td>
                            {isUploadedBatch && (
                              <td>
                                {row.group === "pending" && (
                                  <Button type="button" variant="ghost" onClick={() => stopNumber(row)} disabled={controlBusy}>
                                    <Ban size={14} /> Stop
                                  </Button>
                                )}
                                {row.group === "calling" && (
                                  <Button type="button" variant="ghost" className="hangup-btn" onClick={() => hangUpNumber(row)} disabled={controlBusy}>
                                    <PhoneOff size={14} /> Hang up
                                  </Button>
                                )}
                                {row.group === "stopped" && (
                                  <Button type="button" variant="ghost" onClick={() => resumeNumber(row)} disabled={controlBusy}>
                                    <RotateCcw size={14} /> Resume
                                  </Button>
                                )}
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
          </Card>
        </section>
      )}
    </>
  );
}
