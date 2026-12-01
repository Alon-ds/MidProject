import axios from "axios";
import { useState } from "react";
import type { FormEvent } from "react";
import { Navigate, useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { API, errorMessage } from "../api/client";
import { usersApi } from "../api/services";
import { useAuth } from "../auth/AuthProvider";
import { he } from "../i18n/he";

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const from = (location.state as { from?: string } | null)?.from ?? "/";
  const [email, setEmail] = useState("");
  const [isHost, setIsHost] = useState(false);
  const [error, setError] = useState<string | null>(
    searchParams.get("error") === "session_expired" ? he.common.unauthorized : null,
  );
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={from} replace />;

  async function devLogin(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const { access_token } = await usersApi.devLogin(email, isHost ? ["driver", "host"] : ["driver"]);
      await login(access_token);
      navigate(from, { replace: true });
    } catch (err) {
      if (axios.isAxiosError(err) && !err.response) {
        setError(he.login.networkError);
      } else {
        setError(errorMessage(err));
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="narrow">
      <h1>{he.login.title}</h1>
      <p className="muted">{he.login.subtitle}</p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {/* Full-page navigation: the backend sets the oauth_state cookie, then redirects to Google. */}
      <a className="btn" href={`${API.users}/auth/google`}>
        {he.login.google}
      </a>

      {import.meta.env.DEV && (
        <form className="card stack" onSubmit={devLogin} aria-label={he.login.devTitle}>
          <h2>{he.login.devTitle}</h2>
          <label>
            {he.login.devEmail}
            <input type="email" dir="ltr" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </label>
          <label className="inline">
            <input type="checkbox" checked={isHost} onChange={(e) => setIsHost(e.target.checked)} />
            {he.login.devHost}
          </label>
          <button type="submit" disabled={busy}>
            {he.login.devSubmit}
          </button>
        </form>
      )}
    </section>
  );
}
