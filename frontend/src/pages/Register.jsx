
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Clover } from "lucide-react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";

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

  async function handleSubmit(e) {
    e.preventDefault();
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
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        const nextFieldErrors = {};
        const generalErrors = [];

        detail.forEach((item) => {
          if (!item || typeof item !== "object") return;
          const message = typeof item.msg === "string" ? item.msg : "";
          const location = Array.isArray(item.loc) ? item.loc : [];
          const field = location.find((part) =>
            ["name", "email", "password"].includes(part)
          );

          if (field && message) {
            nextFieldErrors[field] = field === "password" && /8 characters|at least 8/i.test(message)
              ? "Password must be at least 8 characters long"
              : message;
          } else if (message) {
            generalErrors.push(message);
          }
        });

        setFieldErrors(nextFieldErrors);
        setError(generalErrors.join(" ") || (Object.keys(nextFieldErrors).length
          ? ""
          : "Unable to create your account. Please try again."));
      } else {
        setError(typeof detail === "string"
          ? detail
          : "Unable to create your account. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#F8F5FC] flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-3xl shadow-xl shadow-purple-100/50 p-9">
        <div className="flex items-center gap-2 mb-8">
          <div className="bg-[#EDE3F8] p-3 rounded-2xl">
            <Clover size={28} className="text-[#8056A8]" />
          </div>
          <span className="text-2xl font-bold text-[#392B4B]">
            Clover
          </span>
        </div>

        <h1 className="text-3xl font-bold text-[#392B4B]">
          Create your account
        </h1>
        <p className="text-gray-500 mt-2 mb-8">
          Start growing better financial habits.
        </p>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Full name
            </label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your name"
              className="w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:ring-2 focus:ring-purple-300"
            />
            {fieldErrors.name && <p className="mt-2 text-sm text-red-600">{fieldErrors.name}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Email address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:ring-2 focus:ring-purple-300"
            />
            {fieldErrors.email && <p className="mt-2 text-sm text-red-600">{fieldErrors.email}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Create a password"
              className="w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:ring-2 focus:ring-purple-300"
            />
            {fieldErrors.password && <p className="mt-2 text-sm text-red-600">{fieldErrors.password}</p>}
          </div>

          <div>
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Confirm password
            </label>
            <input
              type="password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Enter your password again"
              className="w-full rounded-xl border border-gray-200 px-4 py-3 outline-none focus:ring-2 focus:ring-purple-300"
            />
          </div>

          {error && (
            <p className="text-sm text-red-600 bg-red-50 p-3 rounded-xl">
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full bg-[#8056A8] hover:bg-[#704794] disabled:opacity-60 text-white font-semibold py-3 rounded-xl transition"
          >
            {submitting ? "Creating account..." : "Create account"}
          </button>
        </form>

        <p className="text-center text-sm text-gray-500 mt-7">
          Already have an account?{" "}
          <Link
            to="/login"
            className="text-[#8056A8] font-semibold hover:underline"
          >
            Sign in
          </Link>
        </p>

        <p className="text-center text-xs text-gray-400 mt-5">
          Your money, growing better.
        </p>
      </div>
    </div>
  );
}
