import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import AuthFrame from "../components/AuthFrame";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

export default function Register() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");
  const [fieldErrors, setFieldErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setFieldErrors({});
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      await api.post("/auth/register", {
        name: name.trim(),
        email: email.trim(),
        password,
      });
      await login(email.trim(), password);
      navigate("/dashboard");
    } catch (requestError) {
      const detail = requestError.response?.data?.detail;
      if (Array.isArray(detail)) {
        const nextFieldErrors = {};
        const generalErrors = [];
        detail.forEach((issue) => {
          if (!issue || typeof issue !== "object") return;
          const message = typeof issue.msg === "string" ? issue.msg : "";
          const location = Array.isArray(issue.loc) ? issue.loc : [];
          const field = location.find((part) => ["name", "email", "password"].includes(part));
          if (field && message) {
            nextFieldErrors[field] = field === "password" && /8 characters|at least 8/i.test(message)
              ? "Password must be at least 8 characters long"
              : message;
          } else if (message) {
            generalErrors.push(message);
          }
        });
        setFieldErrors(nextFieldErrors);
        setError(
          generalErrors.join(" ") ||
            (Object.keys(nextFieldErrors).length ? "" : "Unable to create your account. Please try again."),
        );
      } else {
        setError(typeof detail === "string" ? detail : "Unable to create your account. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthFrame>
      <div className="auth-card">
        <h1>Make room to grow</h1>
        <p className="auth-card-subtitle">Create your Clover account and start with a clearer view.</p>
        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="auth-field">
            <label htmlFor="register-name">Full name</label>
            <input id="register-name" autoComplete="name" required value={name} onChange={(event) => setName(event.target.value)} placeholder="Your name" />
            {fieldErrors.name && <p className="auth-error">{fieldErrors.name}</p>}
          </div>
          <div className="auth-field">
            <label htmlFor="register-email">Email address</label>
            <input id="register-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" />
            {fieldErrors.email && <p className="auth-error">{fieldErrors.email}</p>}
          </div>
          <div className="auth-field">
            <label htmlFor="register-password">Password</label>
            <input id="register-password" type="password" autoComplete="new-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Create a password" />
            {fieldErrors.password && <p className="auth-error">{fieldErrors.password}</p>}
          </div>
          <div className="auth-field">
            <label htmlFor="register-confirm-password">Confirm password</label>
            <input id="register-confirm-password" type="password" autoComplete="new-password" required value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} placeholder="Enter your password again" />
          </div>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="action-button action-button-primary" type="submit" disabled={submitting}>
            {submitting ? "Creating account..." : "Create account"}
            {!submitting && <ArrowRight size={17} />}
          </button>
        </form>
        <p className="auth-footer">
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </AuthFrame>
  );
}
