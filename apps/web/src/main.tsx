import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { ErrorBoundary } from "./ErrorBoundary";
import "./styles.css";
import "./midnight-theme.css";
import "./modern2026.css";
import "./homeContrast366Hotfix.css";
import "./themeAccessibility386.css";
import "./accessibility442.css";

const root = document.getElementById("root");

if (!root) {
  throw new Error("Missing #root element");
}

createRoot(root).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);

// Register on localhost and HTTPS. Never cache API or private page data.
// Public SW deliberately ignores Vite /src and HMR while developing.
if ("serviceWorker" in navigator && window.isSecureContext) {
  window.addEventListener("load", () => {
    void navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      // Browser can continue normally without offline launcher support.
    });
  });
}
