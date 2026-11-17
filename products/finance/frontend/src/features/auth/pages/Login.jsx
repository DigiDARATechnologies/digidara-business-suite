import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { GoogleLogin } from '@react-oauth/google';
import { BizBrand } from '../../../components/common/BizBrand';
import { useAuth } from '../../../context/AuthContext';
import { useToast } from '../../../context/ToastContext';
import { 
  FiMail, 
  FiLock, 
  FiEye, 
  FiEyeOff, 
  FiCpu, 
  FiGrid, 
  FiShield, 
  FiFileText, 
  FiDollarSign, 
  FiBarChart2,
  FiPieChart,
  FiActivity,
  FiUsers,
  FiBriefcase,
  FiTrendingUp,
  FiCheckCircle,
  FiChevronRight
} from 'react-icons/fi';

export default function Login() {
  const { user, initializing, login, googleLogin, loading } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const [formData, setFormData] = useState({ email: '', password: '' });
  const [showPassword, setShowPassword] = useState(false);
  const [focusedField, setFocusedField] = useState(null);

  useEffect(() => {
    if (!initializing && user) navigate('/dashboard', { replace: true });
  }, [initializing, navigate, user]);
  
  const handleChange = (e) => {
    setFormData((prev) => ({ ...prev, [e.target.name]: e.target.value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const result = await login(formData.email, formData.password);
    if (result.success) {
      addToast('Successfully logged in!', 'success');
      const requested = location.state?.from;
      navigate(requested ? `${requested.pathname}${requested.search || ''}${requested.hash || ''}` : '/dashboard', { replace: true });
    } else {
      addToast(result.message, 'error');
    }
  };

  const handleGoogleSuccess = async (credentialResponse) => {
    const result = await googleLogin(credentialResponse.credential);
    if (result.success) {
      addToast('Successfully logged in with Google!', 'success');
      const requested = location.state?.from;
      navigate(requested ? `${requested.pathname}${requested.search || ''}${requested.hash || ''}` : '/dashboard', { replace: true });
    } else {
      addToast(result.message, 'error');
    }
  };

  const handleGoogleError = () => {
    addToast('Google login failed or was cancelled.', 'error');
  };

  const features = [
    { icon: FiCpu, title: 'AI Analytics', desc: 'Predictive modeling' },
    { icon: FiGrid, title: 'Live Dashboard', desc: 'Real-time metrics' },
    { icon: FiShield, title: 'Protected Access', desc: 'JWT authentication' },
    { icon: FiFileText, title: 'Invoice Automation', desc: 'Smart billing' },
    { icon: FiDollarSign, title: 'Expense Tracking', desc: 'Auto categorization' },
    { icon: FiBarChart2, title: 'Business Reports', desc: 'Exportable insights' },
  ];

  return (
    <div className="auth-site h-screen w-full flex flex-col lg:flex-row bg-[#180B35] font-sans overflow-hidden">
      
      {/* ==================== LEFT SECTION (Brand Experience 55%) ==================== */}
      <div className="hidden lg:flex flex-col lg:w-[55%] relative bg-[#160B35] z-0 overflow-hidden">
        
        {/* Background Gradients & Layers */}
        <div className="absolute inset-0 z-[-1] pointer-events-none">
          <div className="absolute inset-0 bg-gradient-to-br from-[#160B35] via-[#24104F] to-[#301766]"></div>
          {/* Subtle Azure/Stripe lighting */}
          <div className="absolute top-[-10%] left-[-10%] w-[50%] h-[50%] bg-[#7C3AED]/35 blur-[120px] rounded-full"></div>
          <div className="absolute bottom-[-10%] right-[-10%] w-[50%] h-[50%] bg-[#A890FF]/16 blur-[150px] rounded-full"></div>
          {/* Subtle grid pattern */}
          <div className="absolute inset-0 bg-[url('data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMjAiIGhlaWdodD0iMjAiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PGNpcmNsZSBjeD0iMSIgY3k9IjEiIHI9IjEiIGZpbGw9InJnYmEoMjU1LDI1NSwyNTUsMC4wMykiLz48L3N2Zz4=')] [mask-image:radial-gradient(ellipse_60%_60%_at_50%_50%,#000_20%,transparent_100%)]"></div>
        </div>
        
        <div className="flex flex-col h-full p-8 xl:p-10">
          
          {/* Branding Block (White pill to seamlessly integrate the JPG logo) */}
          <div className="flex-none flex items-center mb-7">
            <div className="w-full max-w-[760px] bg-white/95 rounded-[22px] px-5 py-4 xl:px-6 xl:py-5 flex items-center gap-5 xl:gap-6 shadow-[0_24px_64px_-34px_rgba(0,0,0,0.42)] border border-white/40 backdrop-blur-xl">
              {/* Force logo to blend perfectly into the white block */}
              <div className="w-[132px] xl:w-[150px] h-auto flex items-center justify-center mix-blend-multiply">
                 <a className="biz-brand-link" href="https://finance.bizdara.com/" aria-label="BizDARA Finance home"><BizBrand markOnly /></a>
              </div>
              <div className="w-px h-16 bg-slate-200"></div>
              <div className="min-w-0 flex-1 flex flex-col justify-center">
                <div className="flex flex-wrap items-center gap-3 mb-1.5">
                  <h1 className="text-[#111827] text-[34px] xl:text-[40px] font-[900] tracking-tight leading-[0.95] font-['Plus_Jakarta_Sans']">
                    BizDARA Finance
                  </h1>
                  <span className="px-2 py-0.5 bg-[var(--purple-100)] text-[var(--purple-600)] text-[10px] font-bold rounded-full border border-[var(--border)] flex items-center gap-1 uppercase tracking-wider">
                    <FiCheckCircle size={10} /> Enterprise
                  </span>
                </div>
                <p className="text-slate-500 text-sm font-semibold">
                  AI-Powered Enterprise Finance Management Platform
                </p>
              </div>
            </div>
          </div>

          {/* Hero Section */}
          <div className="flex-none mb-6">
            <h2 className="text-[48px] xl:text-[58px] font-[800] text-white leading-[1] tracking-tight mb-4 font-['Plus_Jakarta_Sans']">
              Smarter Finance.<br />
              <span className="text-[#F59E0B]">Powered by AI.</span>
            </h2>
            <p className="text-slate-300 text-base xl:text-lg font-medium leading-relaxed max-w-xl">
              Manage <strong className="text-white">Students</strong>, <strong className="text-white">Clients</strong>, <strong className="text-white">Invoices</strong>, <strong className="text-white">Expenses</strong>, <strong className="text-white">Reports</strong>, and <strong className="text-white">Analytics</strong> seamlessly in one unified platform.
            </p>
          </div>

          {/* Flexible Bottom Area for Cards & Dashboard */}
          <div className="flex-1 min-h-0 flex flex-col gap-5 relative">
            
            {/* 6 Feature Cards */}
            <div className="grid grid-cols-3 gap-3 xl:gap-4 shrink-0">
              {features.map((feat, idx) => (
                <div key={idx} className="flex flex-col gap-1.5 p-3 xl:p-4 rounded-xl bg-white/10 border border-white/14 backdrop-blur-md hover:bg-white/14 hover:-translate-y-0.5 transition-all duration-300 shadow-sm cursor-default">
                  <div className="flex items-center gap-2">
                    <div className="p-1.5 rounded-lg bg-[var(--purple-100)] text-[var(--accent-500)]">
                      <feat.icon size={16} strokeWidth={2.5} />
                    </div>
                    <h3 className="text-white font-bold text-xs xl:text-sm tracking-wide">{feat.title}</h3>
                  </div>
                  <p className="text-slate-400 text-[11px] xl:text-xs font-medium leading-relaxed">{feat.desc}</p>
                </div>
              ))}
            </div>

            {/* Dashboard Preview */}
            <div className="flex-1 min-h-[122px] max-h-[190px] xl:max-h-[230px] rounded-2xl bg-[#1F1243]/88 border border-white/10 backdrop-blur-2xl p-4 xl:p-5 shadow-[0_-20px_60px_-15px_rgba(0,0,0,0.5)] flex flex-col gap-4 xl:gap-5 overflow-hidden">
              
              {/* Navbar Mock */}
              <div className="flex items-center justify-between border-b border-white/10 pb-4 shrink-0">
                <div className="flex gap-2">
                  <div className="w-3 h-3 rounded-full bg-rose-500"></div>
                  <div className="w-3 h-3 rounded-full bg-[var(--accent-600)]"></div>
                  <div className="w-3 h-3 rounded-full bg-green-500"></div>
                </div>
                <div className="flex items-center gap-3">
                  <div className="w-24 h-2 bg-white/10 rounded-full"></div>
                  <div className="w-8 h-8 rounded-full bg-gradient-to-tr from-[var(--purple-600)] to-[var(--purple-950)] border border-white/20"></div>
                </div>
              </div>

              {/* Main Content Mock */}
              <div className="flex gap-5 min-h-0 flex-1">
                {/* Sidebar Mock */}
                <div className="w-32 flex flex-col gap-3 border-r border-white/10 pr-4 shrink-0">
                  <div className="w-full h-8 bg-[var(--purple-100)] border border-[var(--border)] rounded-lg"></div>
                  <div className="w-full h-8 bg-white/5 rounded-lg"></div>
                  <div className="w-full h-8 bg-white/5 rounded-lg"></div>
                  <div className="w-full h-8 bg-white/5 rounded-lg"></div>
                </div>

                {/* Dashboard Widgets */}
                <div className="flex-1 flex flex-col gap-4">
                  {/* KPI Row */}
                  <div className="flex gap-4 shrink-0">
                    <div className="flex-1 bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-2">
                      <div className="flex items-center justify-between">
                        <FiDollarSign className="text-green-400" size={16} />
                        <span className="text-green-400 text-[10px] font-bold bg-green-500/20 px-1.5 py-0.5 rounded">+14%</span>
                      </div>
                      <div className="w-1/2 h-2 bg-white/20 rounded-full mt-1"></div>
                      <div className="w-3/4 h-4 bg-white/90 rounded-full"></div>
                    </div>
                    <div className="flex-1 bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-2">
                      <div className="flex items-center justify-between">
                        <FiUsers className="text-[var(--accent-500)]" size={16} />
                        <span className="text-[var(--accent-500)] text-[10px] font-bold bg-[var(--purple-100)] px-1.5 py-0.5 rounded">+5%</span>
                      </div>
                      <div className="w-1/2 h-2 bg-white/20 rounded-full mt-1"></div>
                      <div className="w-3/4 h-4 bg-white/90 rounded-full"></div>
                    </div>
                    <div className="flex-1 bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-2">
                      <div className="flex items-center justify-between">
                        <FiCpu className="text-[#F59E0B]" size={16} />
                        <span className="text-white/40 text-[10px] font-bold">AI Analytics</span>
                      </div>
                      <div className="w-full h-1.5 bg-white/10 rounded-full mt-2 overflow-hidden">
                        <div className="w-2/3 h-full bg-gradient-to-r from-[#F59E0B] to-rose-500 rounded-full"></div>
                      </div>
                      <div className="w-1/2 h-2 bg-white/20 rounded-full mt-1"></div>
                    </div>
                  </div>

                  {/* Charts Row */}
                  <div className="flex gap-4 h-32 shrink-0">
                    <div className="flex-[2] bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col">
                      <div className="w-1/3 h-2 bg-white/20 rounded-full mb-4"></div>
                      <div className="flex-1 flex items-end gap-3 border-b border-white/10 pb-1">
                        <div className="flex-1 bg-gradient-to-t from-[var(--purple-600)] to-[var(--accent-500)] rounded-t-sm h-[40%]"></div>
                        <div className="flex-1 bg-gradient-to-t from-[var(--purple-600)] to-[var(--accent-500)] rounded-t-sm h-[60%]"></div>
                        <div className="flex-1 bg-gradient-to-t from-[var(--purple-600)] to-[var(--accent-500)] rounded-t-sm h-[45%]"></div>
                        <div className="flex-1 bg-gradient-to-t from-[var(--purple-600)] to-[var(--accent-500)] rounded-t-sm h-[80%]"></div>
                        <div className="flex-1 bg-gradient-to-t from-[var(--purple-600)] to-[var(--accent-500)] rounded-t-sm h-[70%]"></div>
                        <div className="flex-1 bg-gradient-to-t from-[#F59E0B]/90 to-rose-400/90 rounded-t-sm h-[95%]"></div>
                      </div>
                    </div>
                    <div className="flex-1 bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col items-center justify-center gap-3">
                      <div className="relative flex items-center justify-center">
                        <svg className="w-16 h-16 transform -rotate-90">
                          <circle cx="32" cy="32" r="28" stroke="currentColor" strokeWidth="8" fill="transparent" className="text-white/10" />
                          <circle cx="32" cy="32" r="28" stroke="currentColor" strokeWidth="8" fill="transparent" strokeDasharray="175" strokeDashoffset="44" className="text-[var(--purple-600)]" />
                        </svg>
                        <FiActivity className="absolute text-white/50" size={16} />
                      </div>
                    </div>
                  </div>
                  
                  {/* Table Row */}
                  <div className="flex-1 bg-white/5 border border-white/10 rounded-xl p-4 flex flex-col gap-3">
                     <div className="w-1/4 h-2 bg-white/20 rounded-full mb-1"></div>
                     <div className="h-6 bg-white/5 rounded flex items-center px-3 gap-4">
                        <div className="w-1/4 h-1.5 bg-white/10 rounded-full"></div>
                        <div className="w-1/4 h-1.5 bg-white/10 rounded-full"></div>
                        <div className="w-1/4 h-1.5 bg-white/10 rounded-full"></div>
                     </div>
                     <div className="h-6 bg-white/5 rounded flex items-center px-3 gap-4">
                        <div className="w-1/3 h-1.5 bg-white/10 rounded-full"></div>
                        <div className="w-1/5 h-1.5 bg-white/10 rounded-full"></div>
                        <div className="w-1/4 h-1.5 bg-white/10 rounded-full"></div>
                     </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ==================== RIGHT SECTION (Login Experience 45%) ==================== */}
      <div className="w-full lg:w-[45%] h-full flex flex-col justify-center items-center px-6 md:px-12 xl:px-20 bg-gradient-to-br from-white via-[#F8F5FF] to-[#EFE8FF] relative z-10 overflow-y-auto">
        <div className="pointer-events-none absolute -right-28 top-8 h-72 w-72 rounded-full bg-[#7C3AED]/12 blur-3xl" />
        <div className="pointer-events-none absolute -left-24 bottom-10 h-64 w-64 rounded-full bg-[#A890FF]/14 blur-3xl" />
        
        {/* Mobile Branding (Visible only on small screens) */}
        <div className="relative lg:hidden mb-8 flex flex-col items-center bg-white/95 p-4 rounded-2xl shadow-card border border-[rgba(124,58,237,0.08)] w-full max-w-[400px] backdrop-blur-xl">
          <div className="w-[140px] mb-3">
            <a className="biz-brand-link" href="https://finance.bizdara.com/" aria-label="BizDARA Finance home"><BizBrand markOnly /></a>
          </div>
          <h1 className="text-[#111827] text-xl font-[800] tracking-tight font-['Plus_Jakarta_Sans']">BizDARA Finance</h1>
        </div>

        {/* Premium Login Card */}
        <div className="relative w-full max-w-[440px] bg-white/95 rounded-[24px] shadow-card border border-[rgba(124,58,237,0.08)] p-8 xl:p-10 shrink-0 flex flex-col backdrop-blur-xl">
          
          {/* Login Title */}
          <div className="mb-8">
            <h2 className="text-[32px] font-[800] text-[#111827] tracking-tight mb-2 font-['Plus_Jakarta_Sans']">
              Welcome Back
            </h2>
            <p className="text-slate-500 font-medium text-sm">
              Sign in to access BizDARA Finance
            </p>
          </div>

          <form onSubmit={handleSubmit} className="flex-1 space-y-5">
            
            {/* Email Input */}
            <div className="flex min-w-0 flex-col gap-1.5">
              <label htmlFor="email" className="block text-xs font-bold leading-5 text-slate-700">Email Address</label>
              <div className="relative min-w-0">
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
                  className="block h-[52px] w-full min-w-0 rounded-[12px] border border-[#ECE6FF] bg-white/90 py-0 pl-11 pr-4 text-sm font-medium leading-5 text-[#111827] shadow-sm transition-all placeholder-slate-400 focus:border-[var(--purple-600)] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)]"
                  placeholder="name@company.com"
                />
              </div>
            </div>

            {/* Password Input */}
            <div className="flex min-w-0 flex-col gap-1.5">
              <label htmlFor="password" className="block text-xs font-bold leading-5 text-slate-700">Password</label>
              <div className="relative min-w-0">
                <div className={`absolute inset-y-0 left-0 pl-4 flex items-center pointer-events-none transition-colors ${focusedField === 'password' ? 'text-[var(--purple-600)]' : 'text-slate-400'}`}>
                  <FiLock size={18} />
                </div>
                <input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  required
                  value={formData.password}
                  onChange={handleChange}
                  onFocus={() => setFocusedField('password')}
                  onBlur={() => setFocusedField(null)}
                  className="block h-[52px] w-full min-w-0 rounded-[12px] border border-[#ECE6FF] bg-white/90 py-0 pl-11 pr-12 text-sm font-medium leading-5 text-[#111827] shadow-sm transition-all placeholder-slate-400 focus:border-[var(--purple-600)] focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)]"
                  placeholder="••••••••"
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
            </div>

            {/* Remember Me & Forgot Password */}
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 pt-1 pb-3">
              <div className="group flex min-w-0 items-center gap-2 cursor-pointer">
                <input
                  id="remember"
                  type="checkbox"
                  className="w-4 h-4 border border-slate-300 rounded focus:ring-2 focus:ring-[var(--purple-500)] text-[var(--purple-600)] cursor-pointer transition-all"
                />
                <label htmlFor="remember" className="text-sm font-medium text-slate-600 group-hover:text-slate-900 cursor-pointer select-none transition-colors">
                  Remember me
                </label>
              </div>
              <a href="mailto:senthilkumar@digidaratechnologies.com?subject=DigiDARA%20Finance%20password%20reset%20request" className="text-sm font-semibold leading-5 text-[var(--purple-600)] transition-colors hover:text-[var(--purple-950)]">
                Forgot password?
              </a>
            </div>

            {/* Primary Sign In Button */}
            <button
              type="submit"
              disabled={loading}
              className="w-full h-[52px] bg-gradient-to-r from-[var(--purple-600)] to-[var(--purple-700)] hover:from-[var(--purple-700)] hover:to-[var(--purple-900)] text-white font-bold text-sm rounded-[12px] shadow-button hover:shadow-[0_18px_38px_-18px_rgba(147,51,234,0.9)] hover:-translate-y-[1px] active:translate-y-[1px] transition-all duration-200 flex justify-center items-center disabled:opacity-70 disabled:pointer-events-none"
            >
              {loading ? (
                <div className="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
              ) : 'Sign In'}
            </button>

            <div className="flex items-center gap-4 my-2">
              <div className="flex-1 h-px bg-slate-200"></div>
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-widest">OR</span>
              <div className="flex-1 h-px bg-slate-200"></div>
            </div>

            <div className="w-full flex justify-center">
              <GoogleLogin
                onSuccess={handleGoogleSuccess}
                onError={handleGoogleError}
                text="continue_with"
                size="large"
                width="100%"
                theme="outline"
              />
            </div>

            <p className="rounded-xl border border-[#ECE6FF] bg-[#F8F7FC] px-4 py-3 text-center text-sm font-semibold text-slate-600">
              Need access?{' '}
              <Link to="/register" className="text-[var(--purple-600)] hover:text-[var(--purple-950)]">
                Create a secure account
              </Link>
            </p>
          </form>

        </div>

        {/* Footer */}
        <div className="relative mt-8 flex flex-col items-center gap-1.5 shrink-0">
          <p className="text-[11px] text-slate-400 font-semibold uppercase tracking-wider">Need help?</p>
          <div className="flex items-center gap-3 text-xs text-slate-500 font-medium">
            <a href="mailto:senthilkumar@digidaratechnologies.com?subject=DigiDARA%20Finance%20access%20request" className="hover:text-slate-800 transition-colors">Contact Administrator</a>
            <span className="w-1 h-1 bg-slate-300 rounded-full"></span>
            <a href="mailto:senthilkumar@digidaratechnologies.com?subject=DigiDARA%20Finance%20support" className="hover:text-slate-800 transition-colors">Support Email</a>
          </div>
        </div>

      </div>
    </div>
  );
}
