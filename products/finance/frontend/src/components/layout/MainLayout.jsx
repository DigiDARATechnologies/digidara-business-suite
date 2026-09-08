import React, { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { motion } from "framer-motion";
import Navbar from "./Navbar";
import Sidebar from "./Sidebar";
import CommandPalette from "../common/CommandPalette";
import ChatbotWidget from "../../features/ai/chatbot/ChatbotWidget";

function MainLayout() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const location = useLocation();
  const isReports = location.pathname === "/reports";

  return (
    <div className="authenticated-app min-h-screen bg-[var(--product-background)] text-[var(--product-text)]">
      <Sidebar collapsed={sidebarCollapsed} setCollapsed={setSidebarCollapsed} mobileOpen={mobileSidebarOpen} onMobileClose={() => setMobileSidebarOpen(false)} />
      <CommandPalette />
      <ChatbotWidget compact={isReports} />
      <div className={`min-h-screen transition-[margin] duration-300 ${sidebarCollapsed ? "lg:ml-20" : "lg:ml-60"}`}>
        <Navbar onMenuOpen={() => setMobileSidebarOpen(true)} />
        <motion.main
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
          className="mx-auto w-full max-w-[1680px] px-4 pb-24 pt-3 sm:px-6 sm:pb-24 lg:px-8"
        >
          <Outlet />
        </motion.main>
      </div>
    </div>
  );
}

export default MainLayout;
