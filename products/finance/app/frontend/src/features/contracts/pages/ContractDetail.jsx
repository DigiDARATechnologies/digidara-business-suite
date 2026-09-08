import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { FiArrowLeft, FiCheckCircle, FiEdit2, FiEye, FiFilePlus, FiFileText, FiRefreshCw, FiSend, FiUploadCloud } from 'react-icons/fi';
import { useNavigate, useParams } from 'react-router-dom';
import { activateContract, generateContractPdf, getContract, openContractDocument, sendContractToClient, transitionContract, updateContract, uploadContractDocument } from '../services/contractService';
import { getProjects } from '../../projects/services/projectService';
import ContractForm from '../components/ContractForm';
import { getContractTypeDisplay } from '../utils/contractType';
import ActionButton from '../../../components/ui/ActionButton';
import EmptyState from '../../../components/ui/EmptyState';
import LoadingState from '../../../components/ui/LoadingState';
import Modal from '../../../components/ui/Modal';
import PageHeader from '../../../components/ui/PageHeader';
import StatusBadge from '../../../components/ui/StatusBadge';
import { useToast } from '../../../context/ToastContext';

const uploadTypes = ['Signed Contract', 'Proposal', 'Statement of Work', 'Purchase Order', 'Amendment', 'NDA', 'Agreement', 'Other'];
const size = (bytes) => bytes >= 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
const date = (value, withTime = false) => value ? new Date(value).toLocaleString('en-IN', withTime ? { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' } : { day: '2-digit', month: 'short', year: 'numeric' }) : 'Not set';
const info = (label, value) => <div><p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">{label}</p><p className="mt-1 text-sm font-semibold text-slate-900">{value || 'Not set'}</p></div>;

export default function ContractDetail() {
  const { id } = useParams(); const navigate = useNavigate(); const { addToast } = useToast();
  const [contract, setContract] = useState(null); const [projects, setProjects] = useState([]); const [loading, setLoading] = useState(true); const [busy, setBusy] = useState('');
  const [editing, setEditing] = useState(false); const [confirmSend, setConfirmSend] = useState(false); const [uploading, setUploading] = useState(false);
  const [upload, setUpload] = useState({ file: null, documentType: 'Signed Contract', description: '' }); const [uploadError, setUploadError] = useState('');
  const load = useCallback(async () => { setLoading(true); try { const [contractData, projectRows] = await Promise.all([getContract(id), getProjects()]); setContract(contractData); setProjects(projectRows || []); } catch (error) { addToast(error.response?.data?.message || 'Failed to load contract.', 'error'); } finally { setLoading(false); } }, [id, addToast]);
  useEffect(() => { load(); }, [load]);

  const generatedDocuments = useMemo(() => (contract?.documents || []).filter((item) => item.documentType === 'Generated Contract').sort((a, b) => Number(b.versionNumber || 0) - Number(a.versionNumber || 0)), [contract]);
  const signedDocuments = useMemo(() => (contract?.documents || []).filter((item) => item.documentType === 'Signed Contract').sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt)), [contract]);
  const latestGenerated = generatedDocuments[0]; const latestSigned = signedDocuments[0];
  const client = contract?.project?.client; const clientEmail = client?.email;

  const perform = async (key, action, success) => { setBusy(key); try { await action(); addToast(success, 'success'); await load(); } catch (error) { addToast(error.response?.data?.message || 'Unable to complete the contract action.', 'error'); } finally { setBusy(''); } };
  const transition = (status, message) => perform(status, () => transitionContract(contract.id, { status }), message);
  const preview = (document) => document && openContractDocument(document.id).catch((error) => addToast(error.response?.data?.message || 'Unable to open document.', 'error'));

  if (loading && !contract) return <LoadingState text="Loading contract..." />;
  if (!contract) return <EmptyState title="Contract not found" description="The requested contract could not be loaded." />;
  const customer = client?.clientName || contract.project?.student?.name || contract.client?.clientName || 'Unlinked';

  const submitUpload = async (event) => { event.preventDefault(); if (!upload.file) return setUploadError('Choose a PDF, JPG, JPEG, or PNG file.'); setUploading(true); setUploadError(''); try { await uploadContractDocument(contract.id, upload); setUpload({ file: null, documentType: 'Signed Contract', description: '' }); addToast(upload.documentType === 'Signed Contract' ? 'Signed contract uploaded. You may now activate the contract.' : 'Contract document uploaded securely.', 'success'); await load(); } catch (error) { setUploadError(error.response?.data?.message || 'Document upload failed.'); } finally { setUploading(false); } };

  const workflowActions = () => {
    if (contract.status === 'Draft') return <><ActionButton icon={FiFileText} disabled={Boolean(busy)} onClick={() => perform('generate', () => generateContractPdf(contract.id), 'Contract PDF generated and stored.')}>{busy === 'generate' ? 'Generating...' : generatedDocuments.length ? 'Generate New PDF' : 'Generate Contract PDF'}</ActionButton><ActionButton variant="secondary" icon={FiCheckCircle} disabled={Boolean(busy)} onClick={() => transition('Under Review', 'Contract submitted for review.')}>Submit for Review</ActionButton></>;
    if (['Under Review', 'Approved'].includes(contract.status)) return <><ActionButton icon={FiFileText} disabled={Boolean(busy)} onClick={() => perform('generate', () => generateContractPdf(contract.id), 'Reviewed PDF version generated.')}>{busy === 'generate' ? 'Generating...' : 'Generate / Regenerate PDF'}</ActionButton><ActionButton icon={FiCheckCircle} disabled={Boolean(busy || !latestGenerated || contract.generatedPdfStale)} onClick={() => transition('Ready to Send', 'Contract marked ready to send.')}>Mark Ready to Send</ActionButton>{contract.status === 'Under Review' && <ActionButton variant="secondary" disabled={Boolean(busy)} onClick={() => transition('Draft', 'Contract returned to draft.')}>Return to Draft</ActionButton>}</>;
    if (contract.status === 'Ready to Send') return <><ActionButton variant="secondary" icon={FiRefreshCw} disabled={Boolean(busy)} onClick={() => perform('generate', () => generateContractPdf(contract.id), 'New contract PDF version generated.')}>Generate New PDF</ActionButton><ActionButton variant="secondary" icon={FiEye} disabled={!latestGenerated} onClick={() => preview(latestGenerated)}>Preview PDF</ActionButton><ActionButton icon={FiSend} disabled={Boolean(busy || !latestGenerated || contract.generatedPdfStale || !clientEmail)} onClick={() => setConfirmSend(true)}>Send to Client</ActionButton></>;
    if (['Pending Signature', 'Sent to Client', 'Sent', 'Accepted'].includes(contract.status)) return <><ActionButton variant="secondary" icon={FiEye} disabled={!latestGenerated} onClick={() => preview(latestGenerated)}>View Sent Contract</ActionButton><ActionButton icon={FiCheckCircle} disabled={Boolean(busy || !latestSigned)} onClick={() => perform('activate', () => activateContract(contract.id), 'Contract activated successfully.')}>{busy === 'activate' ? 'Activating...' : 'Mark Contract Active'}</ActionButton></>;
    if (contract.status === 'Active') return <ActionButton variant="secondary" icon={FiEye} disabled={!latestSigned} onClick={() => preview(latestSigned)}>View Signed Contract</ActionButton>;
    return null;
  };

  const timeline = [
    { label: 'Created', at: contract.createdAt },
    ...(contract.workflowHistory || []).map((item) => ({ label: item.description, at: item.createdAt })),
    ...signedDocuments.map((item) => ({ label: 'Signed Contract Uploaded', at: item.createdAt })),
    ...(contract.status === 'Active' ? [{ label: 'Activated', at: contract.acceptedAt || contract.updatedAt }] : []),
  ].sort((a, b) => new Date(a.at) - new Date(b.at));

  return <div className="space-y-6">
    <button onClick={() => navigate('/contracts')} className="inline-flex items-center gap-2 text-sm font-bold text-violet-700"><FiArrowLeft /> Back to Contracts</button>
    <PageHeader tone="purple" eyebrow="Contract" title={contract.title || contract.contractNumber || 'Contract'} description={`${contract.project?.projectName} · ${customer}`} actions={<ActionButton variant="secondary" icon={FiEdit2} onClick={() => setEditing(true)}>Edit Contract</ActionButton>} />

    <section className="rounded-2xl border border-violet-200 bg-gradient-to-br from-white to-violet-50 p-5">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center"><div><p className="text-xs font-bold uppercase tracking-wider text-violet-700">Contract Workflow</p><div className="mt-2"><StatusBadge status={contract.derivedStatus || contract.status} /></div><p className="mt-2 text-sm text-slate-600">Follow the controlled PDF, review, send, signature, and activation process.</p></div><div className="flex flex-wrap gap-2">{workflowActions()}</div></div>
      {contract.generatedPdfStale && <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm font-semibold text-amber-800">Contract details changed after the last PDF was generated. Generate a new version before sending.</p>}
      {!clientEmail && contract.status === 'Ready to Send' && <p className="mt-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm font-semibold text-rose-700">The project client has no valid destination email. Update the existing client record before sending.</p>}
    </section>

    <section className="rounded-2xl border border-slate-200 bg-white p-5"><div className="mb-5 flex items-center justify-between"><h2 className="text-lg font-black text-slate-950">Contract Information</h2><StatusBadge status={contract.derivedStatus || contract.status} /></div><div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">{info('Project', contract.project?.projectName)}{info('Customer', customer)}{info('Contract number', contract.contractNumber)}{info('Contract type', getContractTypeDisplay(contract))}{info('Effective date', date(contract.effectiveDate))}{info('Start date', date(contract.startDate))}{info('End date', date(contract.endDate))}{info('Signed date', date(contract.signedDate))}{info('Contract value', contract.contractValue === null ? 'Not set' : `${contract.currency} ${Number(contract.contractValue).toLocaleString('en-IN')}`)}{info('Payment terms', contract.paymentTerms)}</div>{contract.description && <div className="mt-5">{info('Description', contract.description)}</div>}{contract.notes && <div className="mt-5">{info('Notes', contract.notes)}</div>}</section>

    <section className="rounded-2xl border border-slate-200 bg-white p-5"><div className="mb-4"><h2 className="text-lg font-black text-slate-950">Contract Documents</h2><p className="text-sm text-slate-500">Generated versions and uploaded signed documents remain private and historically available.</p></div>
      <form onSubmit={submitUpload} className="mb-5 grid gap-3 rounded-xl bg-slate-50 p-4 md:grid-cols-[1.3fr_1fr_1.5fr_auto]"><input type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(event) => setUpload((current) => ({ ...current, file: event.target.files?.[0] || null }))} className="rounded-lg border bg-white p-2 text-sm" /><select value={upload.documentType} onChange={(event) => setUpload((current) => ({ ...current, documentType: event.target.value }))} className="h-10 rounded-lg border bg-white px-2 text-sm">{uploadTypes.map((type) => <option key={type}>{type}</option>)}</select><input value={upload.description} onChange={(event) => setUpload((current) => ({ ...current, description: event.target.value }))} placeholder="Description (optional)" className="h-10 rounded-lg border bg-white px-3 text-sm" /><ActionButton type="submit" icon={upload.documentType === 'Signed Contract' ? FiUploadCloud : FiFilePlus} disabled={uploading}>{uploading ? 'Uploading...' : upload.documentType === 'Signed Contract' ? 'Upload Signed Contract' : 'Upload Document'}</ActionButton>{uploadError && <p className="text-sm font-semibold text-rose-700 md:col-span-4">{uploadError}</p>}</form>
      {!contract.documents?.length ? <p className="rounded-xl bg-slate-50 p-5 text-center text-sm text-slate-500">No contract documents available.</p> : <div className="overflow-x-auto rounded-xl border"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="p-3">Filename</th><th className="p-3">Type</th><th className="p-3">Version</th><th className="p-3">Size</th><th className="p-3">Uploaded / Generated by</th><th className="p-3">Date</th><th className="p-3 text-right">Action</th></tr></thead><tbody className="divide-y">{contract.documents.map((document) => <tr key={document.id}><td className="p-3"><p className="font-bold text-slate-900">{document.originalFilename}</p>{document.description && <p className="text-xs text-slate-500">{document.description}</p>}</td><td className="p-3"><span className={`rounded-full px-2 py-1 text-xs font-bold ${document.documentType === 'Signed Contract' ? 'bg-emerald-50 text-emerald-700' : document.documentType === 'Generated Contract' ? 'bg-violet-50 text-violet-700' : 'bg-slate-100 text-slate-700'}`}>{document.documentType}</span></td><td className="p-3">{document.versionNumber ? `v${document.versionNumber}` : '—'}</td><td className="p-3">{size(Number(document.fileSize))}</td><td className="p-3">{document.uploader?.username || 'System'}</td><td className="p-3">{date(document.createdAt, true)}</td><td className="p-3 text-right"><button onClick={() => preview(document)} className="inline-flex items-center gap-1 font-bold text-violet-700"><FiEye /> View / Download</button></td></tr>)}</tbody></table></div>}
    </section>

    <section className="rounded-2xl border border-slate-200 bg-white p-5"><h2 className="text-lg font-black text-slate-950">Contract Activity</h2><div className="mt-4 space-y-3">{timeline.map((item, index) => <div key={`${item.label}-${item.at}-${index}`} className="flex gap-3"><span className="mt-1 h-3 w-3 shrink-0 rounded-full bg-violet-600 ring-4 ring-violet-100" /><div><p className="text-sm font-bold text-slate-900">{item.label}</p><p className="text-xs text-slate-500">{date(item.at, true)}</p></div></div>)}</div></section>

    <Modal isOpen={editing} onClose={() => setEditing(false)} title="Edit Contract"><ContractForm initialData={contract} projects={projects} requireProject onCancel={() => setEditing(false)} onSubmit={async (payload) => { await updateContract(contract.id, payload); setEditing(false); addToast('Contract updated. Generate a new PDF before sending.', 'success'); load(); }} /></Modal>
    <Modal isOpen={confirmSend} onClose={() => !busy && setConfirmSend(false)} title="Confirm Contract Send"><div className="space-y-4"><p className="text-sm text-slate-600">The exact reviewed PDF below will be attached and sent through the configured DigiDARA email account.</p><div className="grid gap-4 rounded-xl bg-slate-50 p-4 sm:grid-cols-2">{info('Client', customer)}{info('Email', clientEmail)}{info('Project', contract.project?.projectName)}{info('Contract number', contract.contractNumber)}{info('PDF version', latestGenerated?.originalFilename)}</div><div className="flex justify-end gap-2"><ActionButton variant="secondary" disabled={Boolean(busy)} onClick={() => setConfirmSend(false)}>Cancel</ActionButton><ActionButton icon={FiSend} disabled={Boolean(busy)} onClick={() => perform('send', async () => { await sendContractToClient(contract.id, latestGenerated.id); setConfirmSend(false); }, 'Contract sent successfully. Status is now Pending Signature.')}>{busy === 'send' ? 'Sending...' : 'Confirm & Send'}</ActionButton></div></div></Modal>
  </div>;
}
