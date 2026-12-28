import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import AppRail from "../components/AppRail";
import { Callout, Card } from "../components/ui";
import { useAuth } from "../state/auth";
import { PRIVACY_CONTACT } from "./Legal";

export default function Account() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Account · Research Coach";
  }, []);

  async function download() {
    setExporting(true);
    setExportError(null);
    try {
      await api.downloadMyData();
    } catch (err) {
      setExportError((err as Error).message);
    } finally {
      setExporting(false);
    }
  }

  async function remove(event: FormEvent) {
    event.preventDefault();
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.deleteAccount(password, confirm);
      signOut();
      navigate("/?deleted=1", { replace: true });
    } catch (err) {
      setDeleteError((err as Error).message);
      setDeleting(false);
    }
  }

  return (
    <div className="shell">
      <AppRail subtitle="Account" />
      <main className="main">
        <div className="main__inner stack" style={{ maxWidth: 720 }}>
        <header className="page-head">
          <h1>Account</h1>
        </header>

        <Card title="Your details">
          <dl className="kv">
            <dt>Name</dt>
            <dd>{user?.name}</dd>
            <dt>Email</dt>
            <dd>{user?.email}</dd>
            <dt>Account type</dt>
            <dd>{user?.role === "mentor" ? "Mentor or advisor" : "Student"}</dd>
          </dl>
        </Card>

        <Card title="Download your data">
          <p className="muted mt-0">
            A file with everything Research Coach stores about your account: your projects and everything in them,
            your notebook, comments, AI conversations and memberships. Your password is never included.
          </p>
          {exportError && <Callout tone="flag">{exportError}</Callout>}
          <button type="button" className="btn btn--quiet" onClick={download} disabled={exporting}>
            {exporting ? "Preparing…" : "Download my data"}
          </button>
        </Card>

        <Card title="Delete your account">
          <p className="muted mt-0">
            This permanently deletes your account and everything that is yours: your projects, notebook entries,
            milestones, comments and AI conversations. Team projects stay with your team, without your name on them.
            It cannot be undone, so download your data first if you might want it.
          </p>
          <form className="stack" onSubmit={remove}>
            <label className="field">
              <span className="field__label">Your password</span>
              <input
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
            <label className="field">
              <span className="field__label">
                Type <code>DELETE</code> to confirm
              </span>
              <input
                type="text"
                autoComplete="off"
                autoCapitalize="characters"
                required
                value={confirm}
                onChange={(e) => setConfirm(e.target.value)}
              />
            </label>
            {deleteError && <Callout tone="flag">{deleteError}</Callout>}
            <div>
              <button
                type="submit"
                className="btn btn--danger"
                disabled={deleting || !password || confirm.trim() !== "DELETE"}
              >
                {deleting ? "Deleting…" : "Delete my account"}
              </button>
            </div>
          </form>
        </Card>

        <p className="faint">
          Read the <Link to="/privacy">privacy policy</Link> and <Link to="/terms">terms of use</Link>. Parents and
          guardians can also email <a href={`mailto:${PRIVACY_CONTACT}`}>{PRIVACY_CONTACT}</a>.
        </p>
        </div>
      </main>
    </div>
  );
}
