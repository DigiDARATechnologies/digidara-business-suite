import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

function PrivateRoute() {
  const { user, initializing } = useAuth();
  const location = useLocation();
  const hasToken = Boolean(localStorage.getItem('token'));

  if (initializing) return <div className="grid min-h-screen place-items-center bg-[#F4F3F7] text-sm font-semibold text-[#686372]">Validating secure session...</div>;
  if (!user || !hasToken) return <Navigate to="/login" replace state={{ from: location }} />;
  return <Outlet />;
}

export default PrivateRoute;
