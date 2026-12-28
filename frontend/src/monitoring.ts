// Error reporting to Sentry, loaded only when VITE_SENTRY_DSN is set, so it
// costs nothing (no download, no requests) when it is off.
//
// Users are students: reports carry no personal data. Email addresses are
// blanked, and URL query strings are removed everywhere, because some pages
// carry secrets there (a password-reset link, for one).

type SentryModule = typeof import("@sentry/browser");

const DSN = import.meta.env.VITE_SENTRY_DSN;
const EMAIL = /[\w.+-]+@[\w-]+(\.[\w-]+)+/g;
let sentry: SentryModule | null = null;

const stripQuery = (url: string) => url.split(/[?#]/)[0];
const redact = (text: string) => text.replace(EMAIL, "[email]");

export async function startMonitoring(): Promise<void> {
  if (!DSN || sentry) return;
  const module = await import("@sentry/browser");
  module.init({
    dsn: DSN,
    environment: import.meta.env.VITE_ENVIRONMENT || import.meta.env.MODE,
    sendDefaultPii: false,
    tracesSampleRate: 0,
    beforeBreadcrumb(crumb) {
      if (crumb.data?.url) crumb.data.url = stripQuery(String(crumb.data.url));
      if (crumb.data?.from) crumb.data.from = stripQuery(String(crumb.data.from));
      if (crumb.data?.to) crumb.data.to = stripQuery(String(crumb.data.to));
      if (crumb.message) crumb.message = redact(crumb.message);
      return crumb;
    },
    beforeSend(event) {
      if (event.request?.url) event.request.url = stripQuery(event.request.url);
      if (event.request) delete event.request.query_string;
      if (event.message) event.message = redact(event.message);
      for (const value of event.exception?.values ?? []) {
        if (value.value) value.value = redact(value.value);
      }
      event.user = undefined;
      return event;
    },
  });
  sentry = module;
}

/** Report an error caught by the app (e.g. by the error boundary). */
export function reportError(error: unknown): void {
  sentry?.captureException(error);
}
