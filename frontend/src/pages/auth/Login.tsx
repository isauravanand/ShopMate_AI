import React, { useState, useEffect } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import GoogleSignInButton from "../../components/ui/buttons/GoogleSignInButton";
import AuthPage from "./AuthPage";
import { CircularProgress, Alert } from "@mui/material";

export default function Login() {
  const { login, googleLogin, isAuthenticated } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const redirectPath = (location.state as any)?.from || "/";

  useEffect(() => {
    if (isAuthenticated) {
      navigate(redirectPath, { replace: true });
    }
  }, [isAuthenticated, navigate, redirectPath]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!email.trim() || !password) {
      setErrorMessage("Please enter both email and password.");
      return;
    }

    setLoading(true);
    try {
      await login({ email: email.trim(), password });
      navigate(redirectPath, { replace: true });
    } catch (err: any) {
      setErrorMessage(err?.message || "Invalid credentials. Please verify and retry.");
    } finally {
      setLoading(false);
    }
  };

  const handleGoogleSuccess = async (credential: string) => {
    setErrorMessage(null);
    setLoading(true);
    try {
      await googleLogin(credential);
      navigate(redirectPath, { replace: true });
    } catch (err: any) {
      setErrorMessage(err?.message || "Google sign-in could not be completed.");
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
            Client Portal
          </span>
          <h1 className="text-2xl font-light text-gray-950 tracking-tight font-serif">
            Sign In to Atelier
          </h1>
          <p className="text-xs text-gray-500 mt-2 leading-relaxed">
            Access your saved shopping bag, orders, and private selections.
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
            <div className="flex justify-between items-center mb-1.5">
              <label className="block text-[11px] uppercase tracking-wider text-gray-600 font-medium">
                Password
              </label>
            </div>
            <input
              type="password"
              required
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
              placeholder="••••••••"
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
                <span>Signing In...</span>
              </>
            ) : (
              <span>Sign In</span>
            )}
          </button>
        </form>

        {/* Switch to Register */}
        <div className="mt-8 pt-6 border-t border-gray-100 text-center">
          <p className="text-xs text-gray-500">
            Do not possess an account yet?{" "}
            <Link
              to="/register"
              className="font-medium text-black hover:underline uppercase tracking-wider text-[11px] ml-1"
            >
              Create Account
            </Link>
          </p>
        </div>
      </div>
    </AuthPage>
  );
}
