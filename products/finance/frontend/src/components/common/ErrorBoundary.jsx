import React from 'react';
import { FiAlertTriangle, FiRefreshCw, FiHome } from 'react-icons/fi';

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    this.setState({ error, errorInfo });
    // Log to console for debugging
    console.error('ErrorBoundary caught:', error, errorInfo);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
    window.location.href = '/';
  };

  handleRefresh = () => {
    window.location.reload();
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-[var(--purple-50)] p-6">
          <div className="max-w-lg w-full bg-white rounded-2xl border border-rose-100 shadow-[0_8px_30px_rgb(239,68,68,0.08)] p-8 text-center animate-fade-in">
            <div className="w-16 h-16 rounded-2xl bg-rose-50 border border-rose-100 flex items-center justify-center mx-auto mb-6">
              <FiAlertTriangle size={32} className="text-rose-500" />
            </div>

            <h1 className="text-2xl font-bold text-slate-900 mb-2">Something went wrong</h1>
            <p className="text-slate-500 text-sm mb-6 leading-relaxed">
              An unexpected error occurred while rendering this page. This has been logged and our team will look into it.
            </p>

            {this.state.error && (
              <details className="text-left mb-6 bg-[var(--purple-50)] rounded-xl p-4 border border-[var(--border)]">
                <summary className="text-xs font-semibold text-slate-500 cursor-pointer select-none">
                  Error Details
                </summary>
                <pre className="mt-2 text-xs text-rose-600 overflow-auto whitespace-pre-wrap break-all">
                  {this.state.error.toString()}
                </pre>
              </details>
            )}

            <div className="flex gap-3 justify-center">
              <button
                onClick={this.handleRefresh}
                className="flex items-center gap-2 px-4 py-2.5 border border-[var(--border)] text-slate-700 font-semibold rounded-xl hover:bg-[var(--purple-100)] transition-all duration-200 text-sm"
              >
                <FiRefreshCw size={15} />
                Refresh Page
              </button>
              <button
                onClick={this.handleReset}
                className="flex items-center gap-2 px-4 py-2.5 bg-brand-primary text-white font-semibold rounded-xl hover:bg-brand-primary-hover transition-all duration-200 text-sm"
              >
                <FiHome size={15} />
                Go to Dashboard
              </button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}

export default ErrorBoundary;
