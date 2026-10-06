import React, { useEffect, useState } from 'react';
import { FiUserPlus, FiUsers, FiMail, FiRefreshCw, FiTrash2, FiShield, FiUser, FiCheckCircle, FiXCircle, FiClock, FiCopy, FiCheck } from 'react-icons/fi';
import PageHeader from '../../../components/ui/PageHeader';
import { useToast } from '../../../context/ToastContext';
import { useAuth } from '../../../context/AuthContext';
import api from '../../../services/api';

import { Navigate } from 'react-router-dom';

export default function TeamManagement() {
  const { user } = useAuth();
  const { addToast } = useToast();
  const [users, setUsers] = useState([]);
  const [invitations, setInvitations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showInviteModal, setShowInviteModal] = useState(false);
  const [inviteForm, setInviteForm] = useState({ email: '', role: 'User' });
  const [inviteSubmitting, setInviteSubmitting] = useState(false);
  const [copiedUrl, setCopiedUrl] = useState(null);
  const [lastInviteUrl, setLastInviteUrl] = useState('');

  const fetchData = async () => {
    setLoading(true);
    try {
      const [usersRes, invitesRes] = await Promise.all([
        api.get('/admin/users'),
        api.get('/team/invitations'),
      ]);
      setUsers(usersRes.data || []);
      setInvitations(invitesRes.data?.invitations || []);
    } catch (err) {
      addToast(err.response?.data?.message || 'Failed to load team data.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'Admin') fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  if (user?.role !== 'Admin') return <Navigate to="/settings" replace />;

  const handleSendInvite = async (e) => {
    e.preventDefault();
    if (!inviteForm.email.trim()) return;
    setInviteSubmitting(true);
    try {
      const res = await api.post('/team/invitations', inviteForm);
      addToast(res.data.message || 'Invitation created.', res.data.emailDelivery?.status === 'sent' ? 'success' : 'error');
      setLastInviteUrl(res.data.inviteUrl || '');
      setInviteForm({ email: '', role: 'User' });
      fetchData();
    } catch (err) {
      addToast(err.response?.data?.message || 'Failed to send invitation.', 'error');
    } finally {
      setInviteSubmitting(false);
    }
  };

  const handleResend = async (invitationId) => {
    try {
      const res = await api.post(`/team/invitations/${invitationId}/resend`);
      addToast(res.data.message || 'Invitation updated.', res.data.emailDelivery?.status === 'sent' ? 'success' : 'error');
      if (res.data.inviteUrl) {
        setLastInviteUrl(res.data.inviteUrl);
        setShowInviteModal(true);
      }
      fetchData();
    } catch (err) {
      addToast(err.response?.data?.message || 'Failed to resend invitation.', 'error');
    }
  };

  const handleRevoke = async (invitationId) => {
    if (!window.confirm('Are you sure you want to revoke this invitation?')) return;
    try {
      await api.delete(`/team/invitations/${invitationId}`);
      addToast('Invitation revoked.', 'success');
      fetchData();
    } catch (err) {
      addToast(err.response?.data?.message || 'Failed to revoke invitation.', 'error');
    }
  };

  const handleToggleStatus = async (targetUser) => {
    const newStatus = targetUser.status === 'Active' ? 'Disabled' : 'Active';
    if (newStatus === 'Disabled' && !window.confirm(`Deactivate ${targetUser.username}?`)) return;
    try {
      await api.patch(`/admin/users/${targetUser.id}/status`, { status: newStatus });
      addToast(`User account set to ${newStatus}.`, 'success');
      fetchData();
    } catch (err) {
      addToast(err.response?.data?.message || 'Action failed.', 'error');
    }
  };

  const handleChangeRole = async (targetUser, newRole) => {
    if (targetUser.role === newRole) return;
    try {
      await api.patch(`/admin/users/${targetUser.id}/role`, { role: newRole });
      addToast(`User role updated to ${newRole}.`, 'success');
      fetchData();
    } catch (err) {
      addToast(err.response?.data?.message || 'Action failed.', 'error');
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
    setCopiedUrl(text);
    addToast('Invitation link copied to clipboard!', 'info');
    setTimeout(() => setCopiedUrl(null), 3000);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        tone="violet"
        eyebrow="Organization Team"
        title="Team Members & Invitations"
        description="Invite colleagues, manage roles, and review member accounts strictly within your organization."
      />

      <div className="flex justify-end">
        <button
          onClick={() => { setLastInviteUrl(''); setShowInviteModal(true); }}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-2.5 text-sm font-bold text-white shadow-md hover:from-violet-700 hover:to-indigo-700 transition"
        >
          <FiUserPlus size={18} /> Invite Team Member
        </button>
      </div>

      {/* Active Team Members */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-black text-slate-900 mb-4 flex items-center gap-2">
          <FiUsers className="text-violet-600" /> Active Members ({users.length})
        </h2>

        {loading ? (
          <div className="py-8 text-center text-slate-500 font-medium">Loading team members...</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs font-bold text-slate-400 uppercase tracking-wider">
                  <th className="pb-3">User</th>
                  <th className="pb-3">Role</th>
                  <th className="pb-3">Status</th>
                  <th className="pb-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/50">
                    <td className="py-3.5">
                      <div className="flex items-center gap-3">
                        <div className="grid h-9 w-9 place-items-center rounded-full bg-violet-100 text-violet-700 font-bold text-sm">
                          {u.username.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <p className="font-bold text-slate-900">{u.username} {u.id === user.id && <span className="text-xs text-violet-600 font-semibold">(You)</span>}</p>
                          <p className="text-xs text-slate-500">{u.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="py-3.5">
                      <select
                        value={u.role}
                        disabled={u.id === user.id}
                        onChange={(e) => handleChangeRole(u, e.target.value)}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 focus:outline-none focus:ring-2 focus:ring-violet-500 disabled:opacity-60"
                      >
                        <option value="User">User</option>
                        <option value="Admin">Admin</option>
                      </select>
                    </td>
                    <td className="py-3.5">
                      <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold ${u.status === 'Active' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'}`}>
                        {u.status === 'Active' ? <FiCheckCircle /> : <FiXCircle />} {u.status}
                      </span>
                    </td>
                    <td className="py-3.5 text-right">
                      {u.id !== user.id && (
                        <button
                          onClick={() => handleToggleStatus(u)}
                          className={`text-xs font-bold px-3 py-1.5 rounded-lg border transition ${u.status === 'Active' ? 'border-rose-200 text-rose-600 hover:bg-rose-50' : 'border-emerald-200 text-emerald-600 hover:bg-emerald-50'}`}
                        >
                          {u.status === 'Active' ? 'Deactivate' : 'Activate'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Pending & Historical Invitations */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-black text-slate-900 mb-4 flex items-center gap-2">
          <FiMail className="text-indigo-600" /> Team Invitations ({invitations.length})
        </h2>

        {loading ? (
          <div className="py-6 text-center text-slate-500">Loading invitations...</div>
        ) : invitations.length === 0 ? (
          <p className="text-sm text-slate-500 py-4">No pending or historical invitations.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-xs font-bold text-slate-400 uppercase tracking-wider">
                  <th className="pb-3">Invited Email</th>
                  <th className="pb-3">Role</th>
                  <th className="pb-3">State</th>
                  <th className="pb-3">Expires At</th>
                  <th className="pb-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-medium">
                {invitations.map((inv) => {
                  const isAccepted = Boolean(inv.acceptedAt);
                  const isRevoked = Boolean(inv.revokedAt);
                  const isExpired = !isAccepted && !isRevoked && new Date(inv.expiresAt) <= new Date();
                  const isPending = !isAccepted && !isRevoked && !isExpired;

                  return (
                    <tr key={inv.id} className="hover:bg-slate-50/50">
                      <td className="py-3.5 font-bold text-slate-900">{inv.email}</td>
                      <td className="py-3.5 text-xs text-slate-600 font-semibold">{inv.role}</td>
                      <td className="py-3.5">
                        {isAccepted && <span className="text-xs font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-md border border-emerald-200">Accepted</span>}
                        {isRevoked && <span className="text-xs font-bold text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md">Revoked</span>}
                        {isExpired && <span className="text-xs font-bold text-rose-600 bg-rose-50 px-2 py-0.5 rounded-md border border-rose-200">Expired</span>}
                        {isPending && <span className="text-xs font-bold text-amber-600 bg-amber-50 px-2 py-0.5 rounded-md border border-amber-200 flex items-center gap-1 w-fit"><FiClock /> Pending</span>}
                      </td>
                      <td className="py-3.5 text-xs text-slate-500">{new Date(inv.expiresAt).toLocaleDateString()}</td>
                      <td className="py-3.5 text-right space-x-2">
                        {isPending && (
                          <>
                            <button
                              onClick={() => handleResend(inv.id)}
                              title="Resend invitation email"
                              className="inline-flex items-center gap-1 text-xs font-bold text-indigo-600 hover:text-indigo-800 px-2.5 py-1 rounded-lg bg-indigo-50"
                            >
                              <FiRefreshCw size={12} /> Resend
                            </button>
                            <button
                              onClick={() => handleRevoke(inv.id)}
                              title="Revoke invitation"
                              className="inline-flex items-center gap-1 text-xs font-bold text-rose-600 hover:text-rose-800 px-2 py-1 rounded-lg bg-rose-50"
                            >
                              <FiTrash2 size={12} /> Revoke
                            </button>
                          </>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Invite Modal */}
      {showInviteModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl border border-slate-200">
            <h3 className="text-xl font-black text-slate-900 mb-1">Invite Team Member</h3>
            <p className="text-xs text-slate-500 mb-5">An invitation link will be sent to your colleague's email.</p>

            <form onSubmit={handleSendInvite} className="space-y-4">
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={inviteForm.email}
                  onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-violet-500"
                  placeholder="colleague@company.com"
                />
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Role</label>
                <select
                  value={inviteForm.role}
                  onChange={(e) => setInviteForm({ ...inviteForm, role: e.target.value })}
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-violet-500"
                >
                  <option value="User">User (Standard Access)</option>
                  <option value="Admin">Admin (Full Management)</option>
                </select>
              </div>

              {lastInviteUrl && (
                <div className="rounded-xl bg-violet-50 p-3 border border-violet-200 text-xs">
                  <p className="font-bold text-violet-900 mb-1">Invitation Link:</p>
                  <div className="flex items-center gap-2">
                    <input type="text" readOnly value={lastInviteUrl} className="w-full bg-white border rounded px-2 py-1 text-slate-700 font-mono text-[11px]" />
                    <button
                      type="button"
                      onClick={() => copyToClipboard(lastInviteUrl)}
                      className="p-1.5 bg-violet-600 text-white rounded hover:bg-violet-700 transition"
                    >
                      {copiedUrl === lastInviteUrl ? <FiCheck size={14} /> : <FiCopy size={14} />}
                    </button>
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInviteModal(false)}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-bold text-slate-600 hover:bg-slate-50"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={inviteSubmitting}
                  className="rounded-xl bg-violet-600 px-4 py-2 text-sm font-bold text-white hover:bg-violet-700 disabled:opacity-50"
                >
                  {inviteSubmitting ? 'Sending...' : 'Send Invitation'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
