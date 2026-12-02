import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { useAuth } from "../auth/AuthContext";

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const isAdmin = user?.role === "ADMIN";

  async function onLogout() {
    await logout();
    navigate("/login");
  }

  return (
    <>
      <header className="topbar">
        <Link to={isAdmin ? "/admin" : "/"} className="brand">
          🛡️ Suraksha<span>Hub</span>
          {isAdmin ? <small className="tag">ADMIN</small> : null}
        </Link>
        <nav aria-label="Main">
          {isAdmin ? (
            <>
              <NavLink to="/admin" end>Dashboard</NavLink>
              <NavLink to="/admin/products">Products</NavLink>
              <NavLink to="/admin/policies">Policies</NavLink>
              <NavLink to="/admin/customers">Customers</NavLink>
              <NavLink to="/admin/audit">Audit log</NavLink>
              <NavLink to="/admin/assistant">Assistant</NavLink>
            </>
          ) : (
            <>
              <NavLink to="/" end>Plans</NavLink>
              {user ? (
                <>
                  <NavLink to="/policies">My policies</NavLink>
                  <NavLink to="/assistant">Ask SurakshaHub</NavLink>
                  <NavLink to="/notifications">Notifications</NavLink>
                  <NavLink to="/profile">Profile</NavLink>
                </>
              ) : null}
            </>
          )}
        </nav>
        <div className="session">
          {user ? (
            <>
              <span>{user.full_name}</span>
              <button type="button" className="link" onClick={() => void onLogout()}>Log out</button>
            </>
          ) : (
            <>
              <Link to="/login">Log in</Link>
              <Link to="/register" className="button small">Sign up</Link>
            </>
          )}
        </div>
      </header>
      <main className="container">
        <Outlet />
      </main>
      <footer className="footer">© SurakshaHub · Demo environment · Payments are simulated</footer>
    </>
  );
}
