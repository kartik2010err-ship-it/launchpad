import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { EnvironmentBanner } from "./components/AppStates";
import { RouteTitle } from "./pageTitles";
import { AuthProvider } from "./state/auth";
import "./styles/theme.css";
import "./styles/poster.css";
import "./styles/landing.css";
import { startMonitoring } from "./monitoring";

void startMonitoring();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <EnvironmentBanner />
        {/* Before App, so a page that sets its own title still wins. */}
        <RouteTitle />
        <App />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
