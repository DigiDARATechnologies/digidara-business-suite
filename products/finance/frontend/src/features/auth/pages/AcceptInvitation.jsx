import React, { useEffect, useState, useMemo } from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import Logo from '../../../components/common/Logo';
import { useToast } from '../../../context/ToastContext';
import { FiUser, FiLock, FiEye, FiEyeOff, FiCheckCircle, FiShield, FiBriefcase } from 'react-icons/fi';
import api from '../../../services/api';

export default function AcceptInvitation() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token');
  const navigate = useNavigate();
  const { addToast } = useToast();

  const [verifying, setVerifying] = useState(true);
  const [verificationError, setVerificationError] = useState('');
  const [inviteDetails, setInviteDetails] = useState(null);

  const [formData, setFormData] = useState({ username: '', password: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState('');

  const passwordChecks = useMemo(() => [
    { label: '10+ characters', valid: formData.password.length >= 10 },
    { label: 'Upper and lower case', valid: /[a-z]/.test(formData.password) && /[A-Z]/.test(formData.password) },
    { label: 'Number and symbol', valid: /\d/.test(formData.password) && /[^A-Za-z0-9]/.test(formData.password) },
  ], [formData.password]);
  const passwordIsStrong = passwordChecks.every((check) => check.valid);

  useEffect(() => {
    if (!token) {
      setVerificationError('No invitation token was provided in the URL.');
      setVerifying(false);
      return;
    }
    const verifyToken = async () => {
      try {
        const res = await api.get(`/team/invitations/verify?token=${encodeURIComponent(token)}`);
        setInviteDetails(res.data);
      } catch (err) {
        setVerificationError(err.response?.data?.message || 'Invalid or expired invitation token.');
      } finally {
        setVerifying(false);
      }
    };
    verifyToken();
  }, [token]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!formData.username.trim() || formData.username.trim().length < 2) {
      setFormError('Please enter your full name.');
      return;
    }
    if (!passwordIsStrong) {
      setFormError('Password must be at least 10 characters and include uppercase, lowercase, number, and symbol.');
      return;
    }

    setSubmitting(true);
    setFormError('');
    try {
      const res = await api.post('/team/invitations/accept', {
        token,
        username: formData.username.trim(),
        password: formData.password,
      });

      if (res.data.token) {
        localStorage.setItem('token', res.data.token);
        localStorage.setItem('user', JSON.stringify({
          id: res.data.id,
          username: res.data.username,
          email: res.data.email,
          role: res.data.role,
          tenantId: res.data.tenantId,
        }));
      }

      addToast('Invitation accepted! Welcome to the team.', 'success');
      window.location.href = '/dashboard';
    } catch (err) {
      setFormError(err.response?.data?.message || 'Failed to accept invitation.');
      addToast(err.response?.data?.message || 'Acceptance failed.', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-site min-h-screen w-full flex flex-col justify-center items-center bg-[#F8FAFC] font-sans p-6">
      
      {/* Logo */}
      <div className="mb-6 flex items-center gap-3 bg-white p-3 pl-4 pr-6 rounded-2xl shadow-sm border border-[var(--border)]">
        <div className="w-[100px]">
          <Logo size="w-full h-auto" className="object-contain mix-blend-multiply" />
        </div>
        <div className="w-px h-8 bg-slate-200"></div>
        <h1 className="text-[#111827] text-base font-[800] tracking-tight font-['Plus_Jakarta_Sans']">DigiDARA AI Finance</h1>
      </div>

      <div className="w-full max-w-[460px] bg-white rounded-[24px] shadow-[0_14px_38px_-34px_rgba(36,21,72,0.18)] border border-[var(--border)] p-8 xl:p-10">
        
        {verifying ? (
          <div className="py-12 text-center text-slate-500 font-medium">Verifying your invitation...</div>
        ) : verificationError ? (
          <div className="space-y-4 text-center py-6">
            <div className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-rose-100 text-rose-600">
              <FiShield size={28} />
            </div>
            <h2 className="text-xl font-bold text-slate-900">Invitation Invalid</h2>
            <p className="text-sm text-slate-500">{verificationError}</p>
            <div className="pt-4">
              <Link to="/login" className="inline-block rounded-xl bg-slate-900 px-6 py-2.5 text-sm font-bold text-white hover:bg-slate-800 transition">
                Return to Login
              </Link>
            </div>
          </div>
        ) : (
          <div>
            <div className="mb-6">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-violet-50 px-3 py-1 text-xs font-bold text-violet-700 border border-violet-200 mb-3">
                <FiBriefcase /> {inviteDetails.tenantName}
              </span>
              <h2 className="text-2xl font-[800] text-[#111827] tracking-tight mb-1 font-['Plus_Jakarta_Sans']">
                Join {inviteDetails.tenantName}
              </h2>
              <p className="text-slate-500 text-xs font-medium">
                You were invited as <strong className="text-slate-800">{inviteDetails.role}</strong> using <strong className="text-slate-800">{inviteDetails.email}</strong>.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Email (Readonly) */}
              <div className="flex flex-col gap-1.5">
                <label className="text-xs font-bold text-slate-700">Email Address</label>
                <input
                  type="email"
                  disabled
                  value={inviteDetails.email}
                  className="w-full px-4 h-[48px] bg-slate-100 border border-slate-200 rounded-[12px] text-slate-600 font-medium text-sm"
                />
              </div>

              {/* Full Name */}
              <div className="flex flex-col gap-1.5">
                <label htmlFor="username" className="text-xs font-bold text-slate-700">Full Name</label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
                    <FiUser size={18} />
                  </div>
                  <input
                    id="username"
                    name="username"
                    type="text"
                    required
                    value={formData.username}
                    onChange={(e) => setFormData({ ...formData, username: e.target.value })}
                    className="w-full pl-11 pr-4 h-[48px] bg-white border border-[var(--border)] rounded-[12px] text-[#111827] focus:outline-none focus:ring-2 focus:ring-violet-500 font-medium text-sm"
                    placeholder="Your full name"
                  />
                </div>
              </div>

              {/* Password */}
              <div className="flex flex-col gap-1.5">
                <label htmlFor="password" className="text-xs font-bold text-slate-700">Set Password</label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none text-slate-400">
                    <FiLock size={18} />
                  </div>
                  <input
                    id="password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={10}
                    value={formData.password}
                    onChange={(e) => setFormData({ ...formData, password: e.target.value })}
                    className="w-full pl-11 pr-12 h-[48px] bg-white border border-[var(--border)] rounded-[12px] text-[#111827] focus:outline-none focus:ring-2 focus:ring-violet-500 font-medium text-sm"
                    placeholder="Min. 10 characters"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute inset-y-0 right-0 pr-4 flex items-center text-slate-400 hover:text-violet-600"
                  >
                    {showPassword ? <FiEyeOff size={18} /> : <FiEye size={18} />}
                  </button>
                </div>
                <div className="grid gap-1 pt-1 text-xs font-semibold text-slate-500">
                  {passwordChecks.map((check) => (
                    <span key={check.label} className={check.valid ? 'text-emerald-600' : 'text-slate-400'}>
                      {check.valid ? 'OK' : '-'} {check.label}
                    </span>
                  ))}
                </div>
              </div>

              {formError && (
                <p className="rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700" role="alert">
                  {formError}
                </p>
              )}

              <button
                type="submit"
                disabled={submitting}
                className="w-full h-[48px] bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-700 hover:to-indigo-700 text-white font-bold text-sm rounded-[12px] shadow-md transition duration-200 disabled:opacity-70"
              >
                {submitting ? 'Accepting...' : 'Accept Invitation & Join'}
              </button>
            </form>
          </div>
        )}
      </div>
    </div>
  );
}
