import { useState } from 'react';
import { Radar, Lock, Mail, AlertCircle, Loader2, ArrowRight } from 'lucide-react';
import { useAuth } from '../../context/useAuth.js';

export default function LoginPage({ onSwitchToRegister }) {
  const { login, sessionMessage, clearSessionMessage } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isSubmitting) return;

    clearSessionMessage();
    setError('');

    const cleanEmail = email.trim();
    if (!cleanEmail || !password) {
      setError('Email and password are required.');
      return;
    }

    setIsSubmitting(true);
    try {
      await login({ email: cleanEmail, password });
    } catch (err) {
      setError(err?.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#09090B] px-4 py-12 text-zinc-100">
      <div className="animate-fade-in w-full max-w-md space-y-6">
        {/* Brand Header */}
        <div className="flex flex-col items-center text-center">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#8B5CF6]/15 ring-1 ring-[#8B5CF6]/40">
            <Radar className="h-6 w-6 text-[#8B5CF6]" />
          </div>
          <h1 className="mt-4 text-xl font-semibold tracking-tight text-white">
            Sign in to Notice Radar
          </h1>
          <p className="mt-1 text-xs text-zinc-400">
            OPSIDIAN Campus Notice Intelligence Platform
          </p>
        </div>

        {/* Form Card */}
        <div className="rounded-2xl border border-[#27272A] bg-[#18181B] p-6 shadow-2xl">
          {sessionMessage && (
            <div
              className="mb-4 flex items-start gap-2 rounded-xl border border-amber-500/35 bg-amber-500/10 p-3 text-xs text-amber-200"
              role="status"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
              <span>{sessionMessage}</span>
            </div>
          )}

          {error && (
            <div
              className="mb-4 flex items-start gap-2 rounded-xl border border-red-500/35 bg-red-500/10 p-3 text-xs text-red-300"
              role="alert"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="login-email"
                className="block text-xs font-medium text-zinc-300"
              >
                Email Address
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-500" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  disabled={isSubmitting}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="student@kiit.ac.in"
                  className="w-full rounded-xl border border-[#27272A] bg-[#09090B] py-2.5 pl-10 pr-3.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none disabled:opacity-60"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="login-password"
                className="block text-xs font-medium text-zinc-300"
              >
                Password
              </label>
              <div className="relative mt-1.5">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-zinc-500" />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  disabled={isSubmitting}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-[#27272A] bg-[#09090B] py-2.5 pl-10 pr-3.5 text-sm text-white placeholder-zinc-500 focus:border-[#8B5CF6] focus:outline-none disabled:opacity-60"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#8B5CF6] px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-[#7C3AED] focus:outline-none focus:ring-2 focus:ring-[#8B5CF6]/50 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Signing in...</span>
                </>
              ) : (
                <>
                  <span>Sign In</span>
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>

          <div className="mt-5 border-t border-[#27272A] pt-4 text-center text-xs text-zinc-400">
            New student?{' '}
            <button
              type="button"
              onClick={onSwitchToRegister}
              className="font-semibold text-[#8B5CF6] hover:text-violet-300"
            >
              Create a student account
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
