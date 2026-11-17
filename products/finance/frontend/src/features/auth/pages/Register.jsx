import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { BizBrand } from '../../../components/common/BizBrand';
import { useToast } from '../../../context/ToastContext';
import { 
  FiMail, FiLock, FiUser, FiBriefcase, FiEye, FiEyeOff, 
  FiCheckCircle, FiShield, FiBarChart2, FiCpu 
} from 'react-icons/fi';
import { useAuth } from '../../../context/AuthContext';

export default function Register() {
  const { user, initializing, register, loading: authLoading } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();

  const [formData, setFormData] = useState({ username: '', email: '', password: '', organizationName: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [focusedField, setFocusedField] = useState(null);
  const [formError, setFormError] = useState('');
  const passwordChecks = useMemo(() => [
    { label: '10+ characters', valid: formData.password.length >= 10 },
    { label: 'Upper and lower case', valid: /[a-z]/.test(formData.password) && /[A-Z]/.test(formData.password) },
    { label: 'Number and symbol', valid: /\d/.test(formData.password) && /[^A-Za-z0-9]/.test(formData.password) },
  ], [formData.password]);
  const passwordIsStrong = passwordChecks.every((check) => check.valid);

  useEffect(() => {
    if (!initializing && user) navigate('/dashboard', { replace: true });
  }, [initializing, navigate, user]);

  const handleChange = (e) => {
    setFormError('');
    setFormData((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const username = formData.username.trim();
    const email = formData.email.trim().toLowerCase();
    const organizationName = formData.organizationName.trim();

    if (username.length < 2) {
      setFormError('Enter your full name.');
      return;
    }

    if (!organizationName || organizationName.length < 2) {
      setFormError('Enter your organization or company name.');
      return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setFormError('Enter a valid email address.');
      return;
    }

    if (!passwordIsStrong) {
      setFormError('Password must be at least 10 characters and include uppercase, lowercase, number, and symbol.');
      return;
    }

    const result = await register({ username, email, password: formData.password, organizationName });
    if (result.success) {
      addToast('Organization account created successfully!', 'success');
      navigate('/dashboard', { replace: true });
    } else {
      setFormError(result.message);
      addToast(result.message, 'error');
    }
  };
  const canCreateAccount = !authLoading;

  const benefits = [
    { icon: FiCheckCircle, text: 'Unlimited client & student tracking' },
    { icon: FiBarChart2, text: 'Smart automated reporting & exports' },
    { icon: FiShield, text: 'Secure authenticated platform access' },
    { icon: FiCpu, text: 'AI-powered financial analytics' },
  ];

  return (
    <div className="auth-site h-screen w-full flex flex-col lg:flex-row bg-[#F8FAFC] font-sans overflow-hidden">
      
      {/* ==================== LEFT SECTION — Branding ==================== */}
      <div className="hidden lg:flex flex-col lg:w-[55%] relative bg-[#2E1065] overflow-hidden p-10 xl:p-14">
        
        {/* Background Layers */}
        <div className="absolute inset-0 pointer-events-none z-[-1]">
          <div className="absolute inset-0 bg-gradient-to-br from-[#3B0764] via-[#581C87] to-[#2E1065]"></div>
          <div className="absolute top-[-10%] right-[-10%] w-[50%] h-[50%] bg-[var(--purple-100)] blur-[120px] rounded-full"></div>
          <div className="absolute bottom-[-10%] left-[-10%] w-[50%] h-[50%] bg-[var(--purple-950)]/15 blur-[120px] rounded-full"></div>
        </div>

        {/* Branding Block */}
        <div className="flex-none flex items-center mb-12">
          <div className="bg-white rounded-2xl p-3 pl-4 pr-6 flex items-center gap-4 shadow-xl border border-white/10 shrink-0">
            <div className="w-[110px] h-auto flex items-center justify-center mix-blend-multiply">
              <a className="biz-brand-link" href="https://finance.bizdara.com/" aria-label="BizDARA Finance home"><BizBrand markOnly /></a>
            </div>
            <div className="w-px h-10 bg-slate-200"></div>
            <div className="flex flex-col justify-center">
              <div className="flex items-center gap-2 mb-0.5">
                <h1 className="text-[#111827] text-lg font-[800] tracking-tight leading-none font-['Plus_Jakarta_Sans']">
                  BizDARA Finance
                </h1>
                <span className="px-2 py-0.5 bg-[var(--purple-100)] text-[var(--purple-600)] text-[10px] font-bold rounded-full border border-[var(--border)] uppercase tracking-wider">
                  Enterprise
                </span>
              </div>
              <p className="text-slate-500 text-xs font-semibold">AI-Powered Enterprise Finance Platform</p>
            </div>
          </div>
        </div>

        {/* Hero */}
        <div className="flex-none mb-10">
          <h2 className="text-[52px] xl:text-[60px] font-[800] text-white leading-[1] tracking-tight mb-5 font-['Plus_Jakarta_Sans']">
            Join the Future<br />
            <span className="text-[#F59E0B]">of Finance.</span>
          </h2>
          <p className="text-slate-300 text-lg font-medium leading-relaxed max-w-lg">
            Create your account and take full control over your organization's financial health with AI-driven insights.
          </p>
        </div>

        {/* Benefits List */}
        <div className="flex-none flex flex-col gap-4 mb-10">
          {benefits.map((b, i) => (
            <div key={i} className="flex items-center gap-4">
              <div className="p-2 rounded-lg bg-[var(--purple-100)] border border-[var(--border)] shrink-0">
                <b.icon className="text-[var(--accent-500)]" size={18} />
              </div>
              <span className="text-slate-200 font-semibold text-base">{b.text}</span>
            </div>
          ))}
        </div>

        {/* Footer */}
        <div className="flex-none mt-auto">
          <p className="text-slate-600 text-xs font-medium">
            © {new Date().getFullYear()} DigiDARA Technologies Pvt Ltd. Enterprise Finance Management Platform.
          </p>
        </div>
      </div>

      {/* ==================== RIGHT SECTION — Register Form ==================== */}
      <div className="w-full lg:w-[45%] h-full flex flex-col justify-center items-center px-6 md:px-12 xl:px-20 bg-[#F8FAFC] overflow-y-auto">
        
        {/* Mobile Branding */}
        <div className="lg:hidden mb-6 flex items-center gap-3 bg-white p-3 pl-4 pr-6 rounded-2xl shadow-sm border border-[var(--border)] w-full max-w-[420px]">
          <div className="w-[90px]">
            <a className="biz-brand-link" href="https://finance.bizdara.com/" aria-label="BizDARA Finance home"><BizBrand markOnly /></a>
          </div>
          <div className="w-px h-8 bg-slate-200"></div>
          <h1 className="text-[#111827] text-base font-[800] tracking-tight font-['Plus_Jakarta_Sans']">BizDARA Finance</h1>
        </div>

        {/* Register Card */}
        <div className="w-full max-w-[440px] bg-white rounded-[24px] shadow-[0_14px_38px_-34px_rgba(36,21,72,0.18)] border border-[var(--border)] p-8 xl:p-10 shrink-0">
          
          {/* Title */}
          <div className="mb-8">
            <h2 className="text-[32px] font-[800] text-[#111827] tracking-tight mb-2 font-['Plus_Jakarta_Sans']">
              Create Account
            </h2>
            <p className="text-slate-500 font-medium text-sm">
              Sign up to get started with BizDARA Finance.
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            
            {/* Full Name */}
            <div className="flex flex-col gap-1.5">
              <label htmlFor="username" className="text-xs font-bold text-slate-700">Full Name</label>
              <div className="relative">
                <div className={`absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none transition-colors ${focusedField === 'username' ? 'text-[var(--purple-600)]' : 'text-slate-400'}`}>
                  <FiUser size={18} />
                </div>
                <input
                  id="username"
                  name="username"
                  type="text"
                  required
                  value={formData.username}
                  onChange={handleChange}
                  onFocus={() => setFocusedField('username')}
                  onBlur={() => setFocusedField(null)}
                  className="w-full pl-11 pr-4 h-[52px] bg-white border border-[var(--border)] rounded-[12px] text-[#111827] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all font-medium placeholder-slate-400 shadow-sm text-sm"
                  placeholder="Your full name"
                />
              </div>
            </div>

            {/* Organization Name */}
            <div className="flex flex-col gap-1.5">
              <label htmlFor="organizationName" className="text-xs font-bold text-slate-700">Organization / Company Name</label>
              <div className="relative">
                <div className={`absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none transition-colors ${focusedField === 'organizationName' ? 'text-[var(--purple-600)]' : 'text-slate-400'}`}>
                  <FiBriefcase size={18} />
                </div>
                <input
                  id="organizationName"
                  name="organizationName"
                  type="text"
                  required
                  value={formData.organizationName}
                  onChange={handleChange}
                  onFocus={() => setFocusedField('organizationName')}
                  onBlur={() => setFocusedField(null)}
                  className="w-full pl-11 pr-4 h-[52px] bg-white border border-[var(--border)] rounded-[12px] text-[#111827] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all font-medium placeholder-slate-400 shadow-sm text-sm"
                  placeholder="Acme Inc. or Business Name"
                />
              </div>
            </div>

            {/* Email */}
            <div className="flex flex-col gap-1.5">
              <label htmlFor="email" className="text-xs font-bold text-slate-700">Email Address</label>
              <div className="relative">
                <div className={`absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none transition-colors ${focusedField === 'email' ? 'text-[var(--purple-600)]' : 'text-slate-400'}`}>
                  <FiMail size={18} />
                </div>
                <input
                  id="email"
                  name="email"
                  type="email"
                  required
                  value={formData.email}
                  onChange={handleChange}
                  onFocus={() => setFocusedField('email')}
                  onBlur={() => setFocusedField(null)}
                  className="w-full pl-11 pr-4 h-[52px] bg-white border border-[var(--border)] rounded-[12px] text-[#111827] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all font-medium placeholder-slate-400 shadow-sm text-sm"
                  placeholder="name@company.com"
                />
              </div>
            </div>

            {/* Password */}
            <div className="flex flex-col gap-1.5">
              <label htmlFor="password" className="text-xs font-bold text-slate-700">Password</label>
              <div className="relative">
                <div className={`absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none transition-colors ${focusedField === 'password' ? 'text-[var(--purple-600)]' : 'text-slate-400'}`}>
                  <FiLock size={18} />
                </div>
                <input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={10}
                  value={formData.password}
                  onChange={handleChange}
                  onFocus={() => setFocusedField('password')}
                  onBlur={() => setFocusedField(null)}
                  className="w-full pl-11 pr-12 h-[52px] bg-white border border-[var(--border)] rounded-[12px] text-[#111827] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all font-medium placeholder-slate-400 shadow-sm text-sm"
                  placeholder="Min. 10 characters"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-4 flex items-center text-slate-400 hover:text-[var(--purple-600)] transition-colors focus:outline-none"
                  aria-label="Toggle password visibility"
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

            {/* Terms notice */}
            <p className="text-xs text-slate-400 font-medium pt-1">
              By creating an account, you agree to our Terms of Service and Privacy Policy.
            </p>

            {formError && (
              <div className="rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700" role="alert" aria-live="polite">
                <p>{formError}</p>
                {formError.includes('already exists for this email') && <Link to="/login" className="mt-2 inline-block font-black text-[var(--purple-700)] underline underline-offset-2">Go to Login</Link>}
              </div>
            )}

            {/* Primary Button */}
            <button
              type="submit"
              disabled={!canCreateAccount}
              title="Create secure account"
              className="w-full h-[52px] bg-gradient-to-r from-[var(--purple-600)] to-[var(--purple-700)] hover:from-[var(--purple-700)] hover:to-[var(--purple-900)] text-white font-bold text-sm rounded-[12px] shadow-[0_4px_14px_0_rgba(15,157,107,0.34)] hover:shadow-[0_6px_20px_rgba(15,157,107,0.24)] hover:-translate-y-[1px] active:translate-y-[1px] transition-all duration-200 flex justify-center items-center disabled:opacity-70 disabled:pointer-events-none"
            >
              {authLoading ? (
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
              ) : 'Create Account'}
            </button>
          </form>

          {/* Sign In link */}
          <p className="mt-6 text-center text-sm text-slate-500 font-medium">
            Already have an account?{' '}
            <Link to="/login" className="text-[var(--purple-600)] hover:text-[var(--purple-950)] font-bold transition-colors">
              Login
            </Link>
          </p>
        </div>

        {/* Footer */}
        <div className="mt-8 flex flex-col items-center gap-1.5 shrink-0">
          <p className="text-[11px] text-slate-400 font-semibold uppercase tracking-wider">Need help?</p>
          <div className="flex items-center gap-3 text-xs text-slate-500 font-medium">
            <a href="mailto:senthilkumar@digidaratechnologies.com?subject=DigiDARA%20Finance%20registration%20access" className="hover:text-slate-800 transition-colors">Contact Administrator</a>
            <span className="w-1 h-1 bg-slate-300 rounded-full"></span>
            <a href="mailto:senthilkumar@digidaratechnologies.com?subject=DigiDARA%20Finance%20support" className="hover:text-slate-800 transition-colors">Support Email</a>
          </div>
        </div>
      </div>
    </div>
  );
}
