import { useEffect } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";

import { AuthProvider, useAuth } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import AppLayout from "./layouts/AppLayout";

import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import Accounts from "./pages/Accounts";
import Budgets from "./pages/Budgets";
import RecurringPayments from "./pages/RecurringPayments";
import FinancialCalendar from "./pages/FinancialCalendar";
import Register from "./pages/Register";

function Placeholder({ title }) {
  return (
    <div className="bg-white rounded-2xl p-8 border border-gray-100">
      <h1 className="text-2xl font-bold text-[#392B4B]">{title}</h1>
      <p className="text-gray-500 mt-2">
        This section is coming soon.
      </p>
    </div>
  );
}

function ApplicationRoutes() {
  const { token, loadUser } = useAuth();

  useEffect(() => {
    if (token) {
      loadUser();
    }
  }, []);

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      <Route
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/transactions" element={<Transactions />} />
        <Route path="/accounts" element={<Accounts />} />
        <Route path="/budgets" element={<Budgets />} />
        <Route path="/recurring" element={<RecurringPayments />} />
        <Route path="/calendar" element={<FinancialCalendar />} />
      </Route>

      <Route
        path="/"
        element={<Navigate to={token ? "/dashboard" : "/login"} replace />}
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ApplicationRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}