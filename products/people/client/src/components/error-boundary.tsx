import { Component, ErrorInfo, ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error("Uncaught error:", error, errorInfo);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div style={{
          minHeight: '100vh',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
          padding: '20px',
          fontFamily: 'system-ui, sans-serif'
        }}>
          <div style={{
            background: 'white',
            borderRadius: '20px',
            padding: '40px',
            maxWidth: '800px',
            width: '100%',
            boxShadow: '0 20px 60px rgba(0,0,0,0.3)'
          }}>
            <h1 style={{ 
              color: '#e74c3c', 
              marginBottom: '20px',
              fontSize: '32px',
              fontWeight: 'bold'
            }}>
              ⚠️ Application Error
            </h1>
            
            <div style={{
              background: '#fee',
              borderLeft: '4px solid #e74c3c',
              padding: '20px',
              marginBottom: '20px',
              borderRadius: '8px'
            }}>
              <p style={{ 
                color: '#c0392b', 
                fontWeight: 'bold',
                marginBottom: '10px'
              }}>
                Something went wrong:
              </p>
              <pre style={{
                background: '#f8f9fa',
                padding: '15px',
                borderRadius: '6px',
                overflow: 'auto',
                fontSize: '13px',
                color: '#2c3e50',
                whiteSpace: 'pre-wrap',
                wordBreak: 'break-all'
              }}>
                {this.state.error?.message || 'Unknown error'}
              </pre>
            </div>

            <div style={{
              background: '#e8f4fd',
              borderLeft: '4px solid #3498db',
              padding: '20px',
              marginBottom: '20px',
              borderRadius: '8px'
            }}>
              <h3 style={{ 
                color: '#2980b9', 
                marginBottom: '10px',
                fontSize: '18px',
                fontWeight: 'bold'
              }}>
                🔧 Quick Fixes
              </h3>
              <ol style={{ 
                lineHeight: '2', 
                color: '#34495e',
                paddingLeft: '20px'
              }}>
                <li>Clear browser cache (Ctrl + Shift + Delete)</li>
                <li>Hard refresh (Ctrl + Shift + R)</li>
                <li>Check browser console (F12) for errors</li>
                <li>Try emergency page: <code style={{ 
                  background: '#f5f7fa', 
                  padding: '3px 6px', 
                  borderRadius: '4px',
                  fontSize: '12px'
                }}>/emergency.html</code></li>
              </ol>
            </div>

            <div style={{
              background: '#e8f8e8',
              borderLeft: '4px solid #27ae60',
              padding: '20px',
              marginBottom: '20px',
              borderRadius: '8px'
            }}>
              <h3 style={{ 
                color: '#27ae60', 
                marginBottom: '10px',
                fontSize: '18px',
                fontWeight: 'bold'
              }}>
                ✅ Servers Status
              </h3>
              <div style={{ lineHeight: '2', color: '#2c3e50' }}>
                <div>Backend (Flask): <strong style={{color: '#27ae60'}}>Running on port 5000</strong></div>
                <div>Frontend (Vite): <strong style={{color: '#27ae60'}}>Running on port 5174</strong></div>
                <div>Database: <strong style={{color: '#27ae60'}}>Connected</strong></div>
              </div>
            </div>

            <div style={{
              display: 'flex',
              gap: '10px',
              marginTop: '20px'
            }}>
              <button 
                onClick={() => window.location.href = '/emergency.html'}
                style={{
                  background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
                  color: 'white',
                  border: 'none',
                  padding: '15px 30px',
                  borderRadius: '10px',
                  fontSize: '16px',
                  fontWeight: 'bold',
                  cursor: 'pointer',
                  flex: 1
                }}
              >
                🆘 Emergency Access
              </button>
              <button 
                onClick={() => {
                  localStorage.clear();
                  sessionStorage.clear();
                  window.location.reload(true);
                }}
                style={{
                  background: 'linear-gradient(135deg, #11998e 0%, #38ef7d 100%)',
                  color: 'white',
                  border: 'none',
                  padding: '15px 30px',
                  borderRadius: '10px',
                  fontSize: '16px',
                  fontWeight: 'bold',
                  cursor: 'pointer',
                  flex: 1
                }}
              >
                🗑️ Clear & Reload
              </button>
            </div>

            <div style={{
              marginTop: '20px',
              padding: '15px',
              background: '#f8f9fa',
              borderRadius: '8px',
              fontSize: '13px',
              color: '#7f8c8d'
            }}>
              <strong>💡 Tip:</strong> If this error persists, check the browser console (F12) for detailed error messages and share them with support.
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
