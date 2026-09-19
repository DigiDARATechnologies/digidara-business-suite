import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Digidara Business Suite",
  description: "AI agents and lead management for growing businesses.",
  icons: {
    icon: "/dilogo.png",
    shortcut: "/dilogo.png",
    apple: "/dilogo.png",
  },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
