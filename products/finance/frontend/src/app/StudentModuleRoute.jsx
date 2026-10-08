import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function StudentModuleRoute({ children }) {
  const { user, initializing } = useAuth();
  if (initializing) return <div className="min-h-screen bg-[#F8F7FC]" />;
  if (!user?.studentsModuleEnabled) return <Navigate to="/dashboard" replace />;
  return children;
}
