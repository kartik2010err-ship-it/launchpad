import { useEffect, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../state/auth";
import { ApiError } from "../api/client";
import { Callout } from "../components/ui";

/** Only same-site paths, so a crafted link cannot bounce a student off-site. */
export function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/home";
}

// Remembers, in this browser, that the age screen said no, so the answer
// can't be changed by going back and picking another year.
const AGE_BLOCK_KEY = "research-coach-age-block";
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];

function ageBlocked(): boolean {
  try {
    return localStorage.getItem(AGE_BLOCK_KEY) === "1";
  } catch {
    return false;
  }
}

export default function SignIn() {
  const { signIn, signUp } = useAuth();
  const [params] = useSearchParams();
  const [mode, setMode] = useState<"in" | "up">(params.get("mode") === "up" ? "up" : "in");
  const intent = params.get("intent"); // "project" | "workspace" | null — informs post-signup copy only
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    role: "student",
    grade_level: 10,
    birth_month: "",
    birth_year: "",
  });
  const [blocked, setBlocked] = useState(ageBlocked);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (params.get("mode") === "up") setMode("up");
  }, [params]);

  useEffect(() => {
    document.title = mode === "in" ? "Sign in · Research Coach" : "Create an account · Research Coach";
  }, [mode]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "in") await signIn(form.email, form.password);
      else
        await signUp({
          name: form.name,
          email: form.email,
          password: form.password,
          role: form.role,
          grade_level: form.role === "student" ? Number(form.grade_level) : null,
          birth_month: Number(form.birth_month),
          birth_year: Number(form.birth_year),
        });
      // Signing in re-renders the app with its signed-in routes, where
      // /sign-in forwards to ?next= (see AfterSignIn in App).
    } catch (err) {
      if (mode === "up" && err instanceof ApiError && err.status === 403) {
        try {
          localStorage.setItem(AGE_BLOCK_KEY, "1");
        } catch {
          /* storage blocked: the server still refuses */
        }
        setBlocked(true);
      } else {
        setError((err as Error).message);
      }
    } finally {
      setBusy(false);
    }
  }

  const switchMode = (value: "in" | "up") => {
    setMode(value);
    setError(null);
  };

  return (
    <main className="auth-page">
      <Link to="/" className="brand auth-page__brand">
        <span className="brand__mark" aria-hidden="true" />
        <span className="brand__text">
          Research Coach
          <span className="brand__sub">Turn an idea into a research question you can defend</span>
        </span>
      </Link>

      <form className="card stack" onSubmit={submit} noValidate={false}>
        <h1 className="sr-only">{mode === "in" ? "Sign in" : "Create an account"}</h1>
        <div className="row" role="tablist" aria-label="Sign in or create an account">
          <button
            type="button"
            role="tab"
            aria-selected={mode === "in"}
            className={`btn btn--small ${mode === "in" ? "" : "btn--quiet"}`}
            onClick={() => switchMode("in")}
          >
            Sign in
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === "up"}
            className={`btn btn--small ${mode === "up" ? "" : "btn--quiet"}`}
            onClick={() => switchMode("up")}
          >
            Create an account
          </button>
        </div>

        {mode === "up" && intent === "workspace" && (
          <p className="faint m-0">Create an account first, then set up your workspace on the next screen.</p>
        )}
        {mode === "up" && intent === "project" && (
          <p className="faint m-0">Create an account first, then start your project on the next screen.</p>
        )}

        {mode === "up" && (
          <label className="field">
            <span className="field__label">Your name</span>
            <input
              type="text"
              name="name"
              autoComplete="name"
              required
              maxLength={120}
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </label>
        )}

        <label className="field">
          <span className="field__label">Email</span>
          <input
            type="email"
            name="email"
            autoComplete="email"
            inputMode="email"
            required
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
          />
        </label>

        <label className="field">
          <span className="field__label">Password</span>
          <input
            type="password"
            name="password"
            autoComplete={mode === "in" ? "current-password" : "new-password"}
            required
            minLength={mode === "up" ? 8 : undefined}
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          {mode === "up" && <span className="faint">At least 8 characters.</span>}
          {mode === "in" && (
            <Link
              to={`/forgot-password${form.email ? `?email=${encodeURIComponent(form.email)}` : ""}`}
              className="faint"
            >
              Forgot password?
            </Link>
          )}
        </label>

        {mode === "up" && (
          <div className="grid-2">
            <label className="field">
              <span className="field__label">I am a</span>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                <option value="student">Student</option>
                <option value="mentor">Mentor or advisor</option>
              </select>
            </label>
            {form.role === "student" && (
              <label className="field">
                <span className="field__label">Grade</span>
                <input
                  type="number"
                  min={7}
                  max={12}
                  value={form.grade_level}
                  onChange={(e) => setForm({ ...form, grade_level: Number(e.target.value) })}
                />
              </label>
            )}
          </div>
        )}

        {mode === "up" && (
          <fieldset className="field m-0" style={{ border: 0, padding: 0 }}>
            <legend className="field__label">When were you born?</legend>
            <div className="age-row">
              <select
                aria-label="Birth month"
                required
                value={form.birth_month}
                onChange={(e) => setForm({ ...form, birth_month: e.target.value })}
              >
                <option value="">Month</option>
                {MONTHS.map((name, i) => (
                  <option key={name} value={i + 1}>
                    {name}
                  </option>
                ))}
              </select>
              <input
                aria-label="Birth year"
                type="number"
                inputMode="numeric"
                placeholder="Year"
                min={1900}
                max={new Date().getFullYear()}
                required
                value={form.birth_year}
                onChange={(e) => setForm({ ...form, birth_year: e.target.value })}
              />
            </div>
            <span className="faint">We don't store your birth date.</span>
          </fieldset>
        )}

        {error && <Callout tone="flag">{error}</Callout>}

        {mode === "up" && blocked ? (
          <Callout tone="note" title="You need to be 13 or older">
            Research Coach accounts are for people 13 and older. Ask a parent, guardian or teacher about other ways to
            get help with your project.
          </Callout>
        ) : (
          <button
            type="submit"
            className="btn"
            disabled={
              busy || !form.email || !form.password || (mode === "up" && (!form.birth_month || !form.birth_year))
            }
          >
            {busy ? "Working…" : mode === "in" ? "Sign in" : "Create account"}
          </button>
        )}
        {mode === "up" && !blocked && (
          <p className="faint m-0">
            By creating an account you agree to the <Link to="/terms">terms of use</Link> and{" "}
            <Link to="/privacy">privacy policy</Link>.
          </p>
        )}

        <p className="faint m-0">
          Demo accounts use the password <code>coach1234</code> — try <code>ava@example.edu</code> for a weak project,{" "}
          <code>priya@example.edu</code> for a strong one, or <code>mentor@example.edu</code> for the advisor view.
        </p>
      </form>
    </main>
  );
}
