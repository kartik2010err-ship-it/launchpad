import { useEffect, type ReactNode } from "react";
import { Link } from "react-router-dom";

/** Where privacy requests go. Shown on both pages. */
export const PRIVACY_CONTACT = "privacy@researchcoach.app";
const UPDATED = "December 28, 2026";

function LegalPage({ title, children }: { title: string; children: ReactNode }) {
  useEffect(() => {
    document.title = `${title} · Research Coach`;
  }, [title]);
  return (
    <main className="legal-page">
      <Link to="/" className="brand auth-page__brand">
        <span className="brand__mark" aria-hidden="true" />
        <span className="brand__text">
          Research Coach
          <span className="brand__sub">Turn an idea into a research question you can defend</span>
        </span>
      </Link>
      <article className="card legal-page__body">
        <h1>{title}</h1>
        <p className="faint">Last updated {UPDATED}</p>
        <p className="legal-page__draft">
          This describes how Research Coach actually works today. It has not yet been reviewed by a lawyer.
        </p>
        {children}
        <p className="faint">
          Questions or requests: <a href={`mailto:${PRIVACY_CONTACT}`}>{PRIVACY_CONTACT}</a>. See also the{" "}
          {title === "Privacy policy" ? <Link to="/terms">terms of use</Link> : <Link to="/privacy">privacy policy</Link>}.
        </p>
      </article>
    </main>
  );
}

export function Privacy() {
  return (
    <LegalPage title="Privacy policy">
      <h2>Who Research Coach is for</h2>
      <p>
        Research Coach helps students plan science-fair research, and helps the teachers and advisors who support
        them. You must be <strong>13 or older</strong> to create an account. We ask for your birth month and year
        when you sign up, only to check that. We do not store your birth date.
      </p>

      <h2>What we collect</h2>
      <ul>
        <li>
          <strong>Your account:</strong> your name, email address, password (stored only as a one-way hash we cannot
          read), whether you are a student or advisor, your grade if you give it, and the date you confirmed you are
          13 or older.
        </li>
        <li>
          <strong>Your work:</strong> what you type into the app, such as project questions, interview answers,
          notebook entries, timelines, poster text, milestones and comments.
        </li>
        <li>
          <strong>Workspaces and teams:</strong> which ones you belong to and your role, and a log of project
          activity that members of the workspace can see.
        </li>
        <li>
          <strong>Security records:</strong> to stop people guessing passwords, we briefly record failed sign-in
          attempts with the email address and the network (IP) address they came from. These expire after five
          minutes and are deleted automatically. Our hosting provider also keeps standard request logs for a limited time.
        </li>
        <li>
          <strong>On your device:</strong> your browser stores a sign-in token so you stay signed in. We do not use
          advertising or tracking cookies.
        </li>
      </ul>

      <h2>How we use it</h2>
      <p>
        Only to run Research Coach for you: to show you and your workspace your work, to coach and score your
        project, and to email you when you ask to reset your password. We do not sell your information, show ads,
        or use your work to advertise to you.
      </p>

      <h2>Who can see your work</h2>
      <ul>
        <li>You, and teammates on a team project.</li>
        <li>
          The owners, leads and advisors of a workspace you join, and other members if your project is set to be
          visible to the workspace.
        </li>
        <li>
          Companies that run parts of the service for us, only as needed to do that: Vercel (hosting), Neon
          (database), Resend (password-reset emails), and, if switched on, Sentry (error reports, sent without your
          name or email) and Anthropic (AI features, which receive the project text needed to answer). The site's
          fonts load from Google Fonts, which receives your network address.
        </li>
      </ul>

      <h2>How long we keep it</h2>
      <p>
        While your account exists. When you delete your account, your data is removed from the live service
        immediately. Copies in our backups expire within 30 days.
      </p>

      <h2>Your choices</h2>
      <ul>
        <li>
          <strong>Download your data</strong> at any time from your Account page.
        </li>
        <li>
          <strong>Delete your account</strong> from your Account page. This removes your projects, notebook,
          comments and everything else that is yours. Team projects stay with the team, without your name on them.
        </li>
        <li>
          Parents and guardians can ask us to see or delete their child's information by emailing us.
        </li>
      </ul>

      <h2>Children under 13</h2>
      <p>
        Research Coach is not for children under 13. If we learn that someone under 13 has an account, we delete
        it and its data.
      </p>

      <h2>Security</h2>
      <p>
        All traffic is encrypted (HTTPS). Passwords are hashed. Access to every project is checked on our servers,
        not only in your browser.
      </p>

      <h2>Changes</h2>
      <p>If we change how we handle your information, we will update this page and its date.</p>
    </LegalPage>
  );
}

export function Terms() {
  return (
    <LegalPage title="Terms of use">
      <h2>Who can use Research Coach</h2>
      <p>
        You must be 13 or older. If you are under 18, you need permission from a parent or guardian, and you should
        use Research Coach with a teacher or advisor who knows about your project.
      </p>

      <h2>Your work is yours</h2>
      <p>
        You keep ownership of what you create. You let us store and process it only to run Research Coach for you
        and the workspaces you choose to join. You can download or delete it at any time.
      </p>

      <h2>Scores are estimates</h2>
      <p>
        Scores, rubrics, novelty checks and readiness figures are the app's estimates. They are not official
        competition results. Always confirm competition rules, safety rules and any approvals your project needs with
        your fair and your teacher. Research Coach cannot tell you whether a project needs SRC or IRB approval.
      </p>

      <h2>Use it fairly</h2>
      <ul>
        <li>Don't share your password or use someone else's account.</li>
        <li>Don't upload anything you don't have the right to share, or anything harmful or unlawful.</li>
        <li>Don't try to access other people's projects or disrupt the service.</li>
        <li>Your work should be your own. Research Coach coaches; it should not write your project for you.</li>
      </ul>
      <p>We may suspend accounts that break these rules.</p>

      <h2>No guarantees</h2>
      <p>
        We work to keep Research Coach available and accurate, but it is provided as it is, without guarantees.
        Keep your own copies of anything important; you can download all your data from your Account page.
      </p>

      <h2>Changes</h2>
      <p>If these terms change, we will update this page and its date.</p>
    </LegalPage>
  );
}
