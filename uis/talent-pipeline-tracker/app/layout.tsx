import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { PrivateRouteGuard } from "@/components/private-route-guard";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Candidaturas | HealthCore",
  description: "Seguimiento de candidaturas y procesos de selección de HealthCore.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="es"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col"><PrivateRouteGuard>{children}</PrivateRouteGuard></body>
    </html>
  );
}
