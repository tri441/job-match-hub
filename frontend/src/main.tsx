import { createRoot } from "react-dom/client";
import App from "./App";
import "./i18n";
import "@fontsource/be-vietnam-pro/400.css";
import "@fontsource/be-vietnam-pro/500.css";
import "@fontsource/be-vietnam-pro/600.css";
import "@fontsource/be-vietnam-pro/700.css";
import "./tokens.css";
import "./global.css";

createRoot(document.getElementById("root")!).render(<App />);
