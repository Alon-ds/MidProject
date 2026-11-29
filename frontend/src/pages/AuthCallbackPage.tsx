import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { usersApi } from "../api/services";
import { useAuth } from "../auth/AuthProvider";
import { he } from "../i18n/he";

/** Google redirects here (GOOGLE_REDIRECT_URI=<origin>/auth/callback). */
export function AuthCallbackPage() {
  const [params] = useSearchParams();
  const { login } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    // The authorization code is single-use; guard against StrictMode double effects.
    if (started.current) return;
    started.current = true;
    const code = params.get("code");
    const state = params.get("state");
    if (!code || !state) {
      setError(he.login.failed);
      return;
    }
    usersApi
      .googleCallback(code, state)
      .then((t) => login(t.access_token))
      .then(() => navigate("/", { replace: true }))
      .catch((e) => setError(errorMessage(e)));
  }, [params, login, navigate]);

  if (error) {
    return (
      <section className="narrow">
        <p className="error" role="alert">
          {he.login.failed} {error}
        </p>
        <Link to="/login">{he.nav.login}</Link>
      </section>
    );
  }
  return <p className="center muted">{he.login.callbackWorking}</p>;
}
