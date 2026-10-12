import React from "react";
import { createRoot } from "react-dom/client";
import Home from "./pages/home";
import { Toaster } from "./components/ui/toaster";
import "./index.css";
createRoot(document.getElementById("root")!).render(<><Home /><Toaster /></>);
