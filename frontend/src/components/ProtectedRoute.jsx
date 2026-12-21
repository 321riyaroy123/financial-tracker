import { Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function ProtectedRoute({ children }) {
  const { token, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F8F5FC]">
        <p className="text-[#8056A8] font-medium">
          Loading Clover...
        </p>
      </div>
    );
  }

  return token ? children : <Navigate to="/login" replace />;
}