import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MachineCore",
  description: "System zarządzania projektami inżynierskimi",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="pl">
      <body>{children}</body>
    </html>
  );
}
