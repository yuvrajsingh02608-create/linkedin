import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import ChangePasswordModal from "./components/ChangePasswordModal";
import ErrorBoundary from "./components/ErrorBoundary";
import { Button, Skeleton } from "./components/ui";
import {
  IconMenu,
  IconMoon,
  IconSun,
  IconUser,
  IconX,
  LogoMark,
} from "./components/ui/Icons";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider, useTheme } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import JobsPage from "./pages/JobsPage";
import LoginPage from "./pages/LoginPage";
import NewJobPage from "./pages/NewJobPage";
import NotFoundPage from "./pages/NotFoundPage";
import PeoplePage from "./pages/PeoplePage";
import RegisterPage from "./pages/RegisterPage";

function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="page-card" aria-busy="true">
        <Skeleton rows={4} height={24} />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  return children;
}

function AppLayout() {
  const { user, logout } = useAuth();
  const { resolvedTheme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [changePwOpen, setChangePwOpen] = useState(false);

  useEffect(() => {
    setMenuOpen(false);
    setMobileNavOpen(false);
  }, [location.pathname]);

  async function handleLogout() {
    setMenuOpen(false);
    setMobileNavOpen(false);
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>

      <header className="app-header">
        <div className="app-header-inner">
          <div className="header-left">
            <Link to={user ? "/jobs" : "/login"} className="brand">
              <LogoMark size={32} />
              <div>
                <span className="brand-title">Talent Finder</span>
                <span className="brand-subtitle">JD-driven candidate discovery</span>
              </div>
            </Link>

            {user && (
              <nav className="main-nav" aria-label="Primary">
                <NavLink
                  to="/jobs"
                  end
                  className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
                >
                  Searches
                </NavLink>
                <NavLink
                  to="/jobs/new"
                  className={({ isActive }) => `nav-link ${isActive ? "nav-link-active" : ""}`}
                >
                  New search
                </NavLink>
              </nav>
            )}
          </div>

          <div className="header-actions">
            <Button
              variant="ghost"
              size="sm"
              className="theme-toggle-btn"
              onClick={toggleTheme}
              data-testid="theme-toggle"
              aria-label={
                resolvedTheme === "dark" ? "Switch to light mode" : "Switch to dark mode"
              }
              title={resolvedTheme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            >
              {resolvedTheme === "dark" ? <IconSun size={16} /> : <IconMoon size={16} />}
              <span className="theme-toggle-label">
                {resolvedTheme === "dark" ? "Light" : "Dark"}
              </span>
            </Button>

            {user && (
              <>
                <div className="user-menu-wrap desktop-only">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm user-menu-trigger"
                    aria-expanded={menuOpen}
                    aria-haspopup="menu"
                    onClick={() => setMenuOpen((prev) => !prev)}
                  >
                    <IconUser size={14} />
                    <span>{user.username}</span>
                    <span aria-hidden="true">▾</span>
                  </button>
                  {menuOpen && (
                    <div className="user-menu-dropdown" role="menu">
                      <button
                        type="button"
                        role="menuitem"
                        className="user-menu-item"
                        onClick={() => {
                          setMenuOpen(false);
                          setChangePwOpen(true);
                        }}
                      >
                        Change password
                      </button>
                      <button
                        type="button"
                        role="menuitem"
                        className="user-menu-item user-menu-danger"
                        onClick={handleLogout}
                      >
                        Log out
                      </button>
                    </div>
                  )}
                </div>

                <button
                  type="button"
                  className="btn btn-secondary btn-sm mobile-menu-btn"
                  aria-expanded={mobileNavOpen}
                  aria-label={mobileNavOpen ? "Close navigation menu" : "Open navigation menu"}
                  onClick={() => setMobileNavOpen((prev) => !prev)}
                >
                  {mobileNavOpen ? <IconX size={18} /> : <IconMenu size={18} />}
                </button>
              </>
            )}
          </div>
        </div>

        {user && mobileNavOpen && (
          <div className="mobile-nav-drawer">
            <nav className="mobile-nav-links" aria-label="Mobile navigation">
              <NavLink
                to="/jobs"
                end
                className={({ isActive }) => `mobile-nav-link ${isActive ? "nav-link-active" : ""}`}
              >
                Searches
              </NavLink>
              <NavLink
                to="/jobs/new"
                className={({ isActive }) => `mobile-nav-link ${isActive ? "nav-link-active" : ""}`}
              >
                New search
              </NavLink>
            </nav>
            <div className="mobile-nav-user">
              <span className="mobile-nav-username">Signed in as {user.username}</span>
              <div className="mobile-nav-actions">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setMobileNavOpen(false);
                    setChangePwOpen(true);
                  }}
                >
                  Change password
                </Button>
                <Button variant="danger-outline" size="sm" onClick={handleLogout}>
                  Log out
                </Button>
              </div>
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="app-main" tabIndex={-1}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/" element={<Navigate to="/jobs" replace />} />
          <Route
            path="/jobs"
            element={
              <ProtectedRoute>
                <JobsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/jobs/new"
            element={
              <ProtectedRoute>
                <NewJobPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/jobs/:id/people"
            element={
              <ProtectedRoute>
                <PeoplePage />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>

      <ChangePasswordModal open={changePwOpen} onClose={() => setChangePwOpen(false)} />
    </div>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <ErrorBoundary>
          <AuthProvider>
            <AppLayout />
          </AuthProvider>
        </ErrorBoundary>
      </ToastProvider>
    </ThemeProvider>
  );
}
