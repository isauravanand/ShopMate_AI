import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import GoogleSignInButton from "../../components/ui/buttons/GoogleSignInButton";
import AuthPage from "./AuthPage";
import { CircularProgress, Alert } from "@mui/material";

export default function Register() {
  const { register, googleLogin, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (isAuthenticated) {
      navigate("/", { replace: true });
    }
  }, [isAuthenticated, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    const cleanEmail = email.trim();
    if (!cleanEmail) {
      setErrorMessage("Please enter a valid email address.");
      return;
    }

    if (password.length < 6) {
      setErrorMessage("Password must contain at least 6 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setLoading(true);
    try {
      await register({ email: cleanEmail, password });
      navigate("/", { replace: true });
    } catch (err: any) {
      if (err?.status === 409 || err?.message?.toLowerCase().includes("registered")) {
        setErrorMessage("An account with this email address already exists. Please sign in.");
      } else {
        setErrorMessage(err?.message || "Registration could not be completed.");
      }
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleSuccess = async (credential: string) => {
    setErrorMessage(null);
    setLoading(true);
    try {
      await googleLogin(credential);
      navigate("/", { replace: true });
    } catch (err: any) {
      setErrorMessage(err?.message || "Google registration failed. Please retry.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthPage>
      <div className="flex flex-col">
        {/* Header */}
        <div className="text-center mb-6">
          <span className="text-[10px] uppercase tracking-[0.3em] font-medium text-gray-400 block mb-2">
            New Client Registration
          </span>
          <h1 className="text-2xl font-light text-gray-950 tracking-tight font-serif">
            Create Client Profile
          </h1>
          <p className="text-xs text-gray-500 mt-2 leading-relaxed">
            Join the atelier for streamlined checkout, saved bags, and private access.
          </p>
        </div>

        {errorMessage && (
          <div className="mb-4">
            <Alert severity="error" onClose={() => setErrorMessage(null)}>
              {errorMessage}
            </Alert>
          </div>
        )}

        {/* Google Authentication */}
        <div className="mb-6">
          <GoogleSignInButton
            disabled={loading}
            onSuccess={handleGoogleSuccess}
            onError={(err) => setErrorMessage(err)}
          />
        </div>

        {/* Divider */}
        <div className="relative flex items-center justify-center my-4">
          <div className="border-t border-gray-200 w-full" />
          <span className="bg-white px-3 text-[10px] uppercase tracking-widest text-gray-400 shrink-0">
            Or with email
          </span>
          <div className="border-t border-gray-200 w-full" />
        </div>

        {/* Form */}
        <form onSubmit={handleSubmit} className="space-y-4 mt-2">
          <div>
            <label className="block text-[11px] uppercase tracking-wider text-gray-600 font-medium mb-1.5">
              Email Address
            </label>
            <input
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={loading}
              placeholder="name@domain.com"
              className="w-full text-xs px-3.5 py-3 bg-white border border-gray-200 focus:border-black focus:outline-none transition-colors"
            />
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-gray-600 font-medium mb-1.5">
              Password
            </label>
            <input
              type="password"
              required
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
              placeholder="Minimum 6 characters"
              className="w-full text-xs px-3.5 py-3 bg-white border border-gray-200 focus:border-black focus:outline-none transition-colors"
            />
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-gray-600 font-medium mb-1.5">
              Confirm Password
            </label>
            <input
              type="password"
              required
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              disabled={loading}
              placeholder="Re-enter password"
              className="w-full text-xs px-3.5 py-3 bg-white border border-gray-200 focus:border-black focus:outline-none transition-colors"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full bg-black text-white text-xs uppercase tracking-[0.2em] font-medium py-3.5 hover:bg-neutral-800 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2 mt-2"
          >
            {loading ? (
              <>
                <CircularProgress size={16} sx={{ color: "white" }} />
                <span>Creating Profile...</span>
              </>
            ) : (
              <span>Create Account</span>
            )}
          </button>
        </form>

        {/* Switch to Login */}
        <div className="mt-8 pt-6 border-t border-gray-100 text-center">
          <p className="text-xs text-gray-500">
            Already possess an account?{" "}
            <Link
              to="/login"
              className="font-medium text-black hover:underline uppercase tracking-wider text-[11px] ml-1"
            >
              Sign In
            </Link>
          </p>
        </div>
      </div>
    </AuthPage>
  );
}
