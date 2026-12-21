import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Clover,
  LayoutDashboard,
  ArrowLeftRight,
  Wallet,
  Target,
  Repeat,
  CalendarDays,
  Settings,
  LogOut,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";

const navigation = [
  { name: "Overview", path: "/dashboard", icon: LayoutDashboard },
  { name: "Transactions", path: "/transactions", icon: ArrowLeftRight },
  { name: "Accounts", path: "/accounts", icon: Wallet },
  { name: "Budgets", path: "/budgets", icon: Target },
  { name: "Recurring payments", path: "/recurring", icon: Repeat },
  { name: "Financial calendar", path: "/calendar", icon: CalendarDays },
];

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <div className="min-h-screen bg-[#F8F7FA] md:flex">
      <aside className="w-full md:w-64 bg-white border-r border-gray-100 md:min-h-screen p-6">
        <div className="flex items-center gap-3 mb-10">
          <div className="bg-[#EDE3F8] p-2.5 rounded-xl">
            <Clover className="text-[#8056A8]" size={25} />
          </div>
          <span className="text-2xl font-bold text-[#392B4B]">
            Clover
          </span>
        </div>

        <p className="text-xs font-semibold uppercase tracking-wider text-gray-400 mb-4">
          Workspace
        </p>

        <nav className="space-y-1">
          {navigation.map(({ name, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/dashboard"}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition ${
                  isActive
                    ? "bg-[#F0E8F8] text-[#8056A8]"
                    : "text-gray-500 hover:bg-gray-50 hover:text-gray-800"
                }`
              }
            >
              <Icon size={19} />
              {name}
            </NavLink>
          ))}
        </nav>

        <div className="mt-10 pt-6 border-t border-gray-100">
          <p className="text-sm font-semibold text-gray-800">
            {user?.name || "Clover user"}
          </p>
          <p className="text-xs text-gray-400 mt-1 truncate">
            {user?.email}
          </p>

          <button
            onClick={handleLogout}
            className="mt-5 flex items-center gap-3 text-sm text-gray-500 hover:text-red-500 transition"
          >
            <LogOut size={18} />
            Sign out
          </button>
        </div>
      </aside>

      <main className="flex-1 min-w-0 p-5 md:p-9">
        <Outlet />
      </main>
    </div>
  );
}