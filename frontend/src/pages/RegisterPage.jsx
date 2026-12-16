import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Button, Input, Skeleton } from "../components/ui";
import { IconEye, IconEyeOff, LogoMark } from "../components/ui/Icons";
import { useAuth } from "../context/AuthContext";

function getPasswordStrength(pw) {
  if (!pw) return { label: "", tone: "neutral" };
  let score = 0;
  if (pw.length >= 8) score += 1;
  if (pw.length >= 12) score += 1;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score += 1;
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) score += 1;
  if (score <= 1) return { label: "Weak — use 8+ chars with letters and numbers", tone: "danger" };
  if (score <= 2) return { label: "Fair — add uppercase or symbols to strengthen", tone: "warning" };
  return { label: "Strong password", tone: "success" };
}

export default function RegisterPage() {
  const { user, loading, allowRegistration, register } = useAuth();
  const navigate = useNavigate();

  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [password2, setPassword2] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    document.title = "Register · Talent Finder";
  }, []);

  const liveValidation = useMemo(() => {
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      return "Please enter a valid email address.";
    }
    if (password && password.length < 8) {
      return "Password must be at least 8 characters.";
    }
    if (password2 && password !== password2) {
      return "Passwords do not match.";
    }
    return "";
  }, [email, password, password2]);

  const strength = useMemo(() => getPasswordStrength(password), [password]);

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

  if (!allowRegistration) {
    return (
      <section className="auth-shell">
        <div className="auth-card">
          <div className="auth-brand">
            <LogoMark size={40} />
            <h1 className="auth-title">Registration Disabled</h1>
            <p className="auth-subtitle">
              Self-registration is currently disabled. Please contact an administrator.
            </p>
          </div>
          <p className="auth-footer-link">
            <Link to="/login">Back to Log in</Link>
          </p>
        </div>
      </section>
    );
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (!username.trim() || !email.trim() || !password || !password2) {
      setError("All fields are required.");
      return;
    }
    if (liveValidation) {
      setError(liveValidation);
      return;
    }

    setSubmitting(true);
    try {
      await register({
        username: username.trim(),
        email: email.trim(),
        password,
        password2,
      });
      navigate("/jobs", { replace: true });
    } catch (err) {
      setError(err.response?.data?.detail || "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="auth-shell">
      <div className="auth-card">
        <div className="auth-brand">
          <LogoMark size={40} />
          <h1 className="auth-title">Create Account</h1>
          <p className="auth-subtitle">Register for Talent Finder</p>
        </div>

        <div aria-live="polite">
          {(error || liveValidation) && (
            <div className="alert alert-error" role="alert">
              {error || liveValidation}
            </div>
          )}
        </div>

        <form onSubmit={handleSubmit} className="form-stack" noValidate>
          <Input
            id="reg-username"
            label="Username"
            type="text"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            disabled={submitting}
            required
          />

          <Input
            id="reg-email"
            label="Email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            disabled={submitting}
            required
          />

          <div className="form-field">
            <label htmlFor="reg-password" className="form-label">
              Password
            </label>
            <div className="password-input-wrap">
              <input
                id="reg-password"
                type={showPassword ? "text" : "password"}
                className="form-control"
                autoComplete="new-password"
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
            {strength.label && (
              <p className={`password-strength password-strength-${strength.tone}`}>
                {strength.label}
              </p>
            )}
          </div>

          <Input
            id="reg-password2"
            label="Confirm Password"
            type={showPassword ? "text" : "password"}
            autoComplete="new-password"
            value={password2}
            onChange={(e) => setPassword2(e.target.value)}
            disabled={submitting}
            required
          />

          <Button
            type="submit"
            variant="primary"
            className="auth-submit"
            loading={submitting}
          >
            {submitting ? "Creating account..." : "Register"}
          </Button>
        </form>

        <p className="auth-footer-link">
          Already have an account? <Link to="/login">Log in</Link>
        </p>
      </div>
    </section>
  );
}
