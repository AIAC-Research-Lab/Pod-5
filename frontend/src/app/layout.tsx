import type { Metadata } from "next";
import "./globals.css";
import { Providers } from "@/shared/components/Providers";

export const metadata: Metadata = {
  title: "ClaimPilot | Intelligent Claims Management",
  description:
    "Insurance claims intelligence, fraud detection, and human-led adjudication.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): React.ReactElement {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
