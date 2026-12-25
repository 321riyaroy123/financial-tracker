import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowLeftRight,
  CalendarDays,
  Clover,
  LayoutDashboard,
  LogOut,
  Repeat,
  Target,
  Wallet,
} from "lucide-react";
import { BotanicalSprig } from "../components/BotanicalSprig";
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
  const { pathname } = useLocation();
  const navRef = useRef(null);
  const [indicator, setIndicator] = useState({ top: 0, height: 0, visible: false });

  useEffect(() => {
    const activeLink = navRef.current?.querySelector('[aria-current="page"]');
    if (!activeLink) {
      setIndicator((current) => ({ ...current, visible: false }));
      return;
    }
    setIndicator({ top: activeLink.offsetTop, height: activeLink.offsetHeight, visible: true });
  }, [pathname]);

  async function handleSignOut() {
    await logout();
    navigate("/login");
  }

  const firstName = user?.name?.trim().split(/\s+/)[0] || "there";

  return (
    <div className="clover-app">
      <aside className="clover-sidebar">
        <div className="brand-lockup">
          <span className="brand-mark"><Clover size={23} strokeWidth={2.2} /></span>
          <span className="brand-wordmark">Clover<small>money, in balance</small></span>
        </div>

        <p className="sidebar-caption">Your garden</p>
        <nav className="nav-list" ref={navRef} aria-label="Main navigation">
          <div
            className="nav-indicator"
            aria-hidden="true"
            style={{
              height: `${indicator.height}px`,
              opacity: indicator.visible ? 1 : 0,
              transform: `translateY(${indicator.top}px)`,
            }}
          />
          {navigation.map(({ name, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/dashboard"}
              className="nav-link"
              aria-current={pathname === path ? "page" : undefined}
            >
              <Icon size={18} strokeWidth={pathname === path ? 2 : 1.8} />
              <span>{name}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-art" aria-hidden="true">
          <BotanicalSprig className="sidebar-sprig" />
          <p className="sidebar-note">A little care today<br />makes room for tomorrow.</p>
        </div>

        <div className="sidebar-account">
          <div className="sidebar-user-copy">
            <p className="sidebar-user-name">{user?.name || "Clover user"}</p>
            <p className="sidebar-user-email">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            className="sign-out-button"
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={18} />
          </button>
        </div>
      </aside>

      <main className="clover-main">
        <header className="app-topbar">
          <div>
            <p className="topbar-kicker">A little room to grow</p>
            <p className="topbar-greeting">Good to see you, {firstName}</p>
          </div>
          <BotanicalSprig className="topbar-sprig" />
        </header>
        <div className="route-stage" key={pathname}>
          <Outlet />
        </div>
      </main>
    </div>
  );
}
