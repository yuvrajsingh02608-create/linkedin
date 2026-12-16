import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Button, Input, Skeleton } from "../components/ui";
import { IconEye, IconEyeOff, LogoMark } from "../components/ui/Icons";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { user, loading, allowRegistration, sessionMessage, login, clearSessionMessage } =
    useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = location.state?.from?.pathname || "/jobs";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    document.title = "Log in · Talent Finder";
  }, []);

  if (loading) {
    return (
      <section className="auth-shell">
        <div className="auth-card">
          <Skeleton rows={4} height={24} />
        </div>
      </section>
    );
  }

  if (user) {
    return <Navigate to="/jobs" replace />;
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    clearSessionMessage();

    if (!username.trim() || !password) {
      setError("Please enter both username and password.");
      return;
    }

    setSubmitting(true);
    try {
      await login({ username: username.trim(), password });
      navigate(from, { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || "Unable to log in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  const displayMessage = error || sessionMessage;

  return (
    <section className="auth-shell">
      <div className="auth-card">
        <div className="auth-brand">
          <LogoMark size={40} />
          <h1 className="auth-title">Talent Finder</h1>
          <p className="auth-subtitle">Sign in to manage your candidate searches</p>
        </div>

        <div aria-live="polite">
          {displayMessage && (
            <div className="alert alert-error" role="alert">
              {displayMessage}
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="form-stack" noValidate>
          <Input
            id="login-username"
            label="Username"
            type="text"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            disabled={submitting}
            required
          />

          <div className="form-field">
            <label htmlFor="login-password" className="form-label">
              Password
            </label>
            <div className="password-input-wrap">
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                className="form-control"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
                required
              />
              <button
                type="button"
                className="btn btn-secondary btn-sm password-toggle-btn"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <IconEyeOff size={15} /> : <IconEye size={15} />}
                <span>{showPassword ? "Hide" : "Show"}</span>
              </button>
            </div>
          </div>

          <Button
            type="submit"
            variant="primary"
            className="auth-submit"
            loading={submitting}
          >
            {submitting ? "Logging in..." : "Log in"}
          </Button>
        </form>

        {allowRegistration && (
          <p className="auth-footer-link">
            Don&apos;t have an account? <Link to="/register">Register</Link>
          </p>
        )}
      </div>
    </section>
  );
}
