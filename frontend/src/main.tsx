import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { EnvironmentBanner } from "./components/AppStates";
import { AuthProvider } from "./state/auth";
import "./styles/theme.css";
import { startMonitoring } from "./monitoring";

void startMonitoring();

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <EnvironmentBanner />
        <App />
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
