import React from "react";
import { createRoot } from "react-dom/client";
import Landing from "./Landing";
import "./globals.css";
import "./theme-overrides.css";
createRoot(document.getElementById("root")!).render(<Landing />);
