import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { registerSW } from "virtual:pwa-register";
import App from "./App";
import { warmUp } from "./api/sse";
import "./index.css";

registerSW({ immediate: true });
// La API en Vercel se apaga tras ~5 min sin uso: se despierta mientras la persona escribe o habla.
warmUp();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
