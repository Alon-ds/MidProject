import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/AuthProvider";
import { he } from "../i18n/he";

export function Layout() {
  const { user, logout, hasRole } = useAuth();
  return (
    <>
      <header className="topbar">
        <span className="brand">{he.appName}</span>
        <nav aria-label="ראשי">
          <NavLink to="/">{he.nav.search}</NavLink>
          <NavLink to="/bookings">{he.nav.bookings}</NavLink>
          {hasRole("host") && (
            <NavLink to="/host" end>
              {he.nav.host}
            </NavLink>
          )}
          {hasRole("host") && <NavLink to="/host/camera">{he.nav.camera}</NavLink>}
          <NavLink to="/chat">{he.nav.chat}</NavLink>
          <NavLink to="/appeals">{he.nav.appeals}</NavLink>
        </nav>
        {user && (
          <span className="userbox">
            <span className="muted small" dir="ltr">
              {user.email}
            </span>
            <button type="button" className="link" onClick={logout}>
              {he.nav.logout}
            </button>
          </span>
        )}
      </header>
      <main className="page">
        <Outlet />
      </main>
    </>
  );
}
