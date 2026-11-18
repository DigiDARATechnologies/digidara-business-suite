import { Download, Eye, FileSpreadsheet, RefreshCw, Sheet, Trash2, UploadCloud } from "lucide-react";
import { ChangeEvent, FormEvent, useState } from "react";
import toast from "react-hot-toast";
import { useCampaigns } from "../api/campaigns";
import { downloadBulkUploadResults, useBulkUploads, useDeleteBulkUpload, useRunSheet, useRunUpload, useSheetStatus } from "../api/calls";
import { getErrorMessage } from "../api/client";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import "./BulkCalling.css";

const columns = ["Name", "Phone", "Language", "Status", "Investigated Course", "Internship or Course", "Course Duration"];

// Placeholder numbers: users must replace them with real, consented numbers before uploading.
const sampleRows = [
  ["Arun Kumar", "+919876543210", "English", "Pending", "Python Full Stack", "Course", "3 Months"],
  ["Priya Ramesh", "9876543211", "Tamil", "Pending", "Data Science", "Internship", "6 Months"],
  ["Karthik S", "+919876543212", "English", "Pending", "Digital Marketing", "Course", "2 Months"],
  ["Divya Lakshmi", "9876543213", "Tamil", "Pending", "Java Full Stack", "Internship", "1 Month"],
  ["Mohammed Faizal", "+919876543214", "English", "Pending", "AI & Machine Learning", "Course", "4 Months"],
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

  function viewUpload(url: string) {
    setTriggeredUrl(url);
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
          <p className="upload-hint">Same column recognition applies to uploaded files as to Google Sheets — header names like "Phone No" or "Ph No" are matched automatically either way.</p>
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
                        {upload.cancelled ? ` · ${upload.cancelled} cancelled` : ""}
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
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold">Campaign progress</h2>
              <div className="flex items-center gap-2">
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
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Row</th>
                      <th>Name</th>
                      <th>Phone</th>
                      <th>Language</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {statusRows.map((row) => (
                      <tr
                        key={row.row_number}
                        className={row.status.trim().toLowerCase() === "ongoing" ? "row-active" : ""}
                      >
                        <td>{row.row_number}</td>
                        <td>{row.name || "—"}</td>
                        <td>{row.phone || "—"}</td>
                        <td>{row.language || "—"}</td>
                        <td><Badge>{row.status || "queue"}</Badge></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </section>
      )}
    </>
  );
}
