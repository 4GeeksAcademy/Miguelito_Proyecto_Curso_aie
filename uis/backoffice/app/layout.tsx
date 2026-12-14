import type { Metadata } from "next";
import { PrivateRouteGuard } from "../components/private-route-guard";
import "./globals.css";

export const metadata: Metadata = {
  title: "HealthCore Backoffice",
  description: "Herramientas internas de operaciones de HealthCore.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="es">
      <body>
        <PrivateRouteGuard>{children}</PrivateRouteGuard>
      </body>
    </html>
  );
}