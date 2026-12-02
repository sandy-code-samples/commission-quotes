import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { httpGenerateQuote } from "./quotes/httpGenerateQuote";
import { QuotePage } from "./quotes/QuotePage";
import "./styles.css";

const root = document.getElementById("root");
if (!root) throw new Error("index.html has no #root element");

createRoot(root).render(
  <StrictMode>
    <QuotePage generateQuote={httpGenerateQuote} />
  </StrictMode>,
);
