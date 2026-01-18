import type { Metadata } from "next";
import { Cinzel, Cormorant_Garamond } from "next/font/google";
import "./globals.css";
import DashboardLayout from "@/components/DashboardLayout";
import { Toaster } from "sonner";

const cinzel = Cinzel({
  variable: "--font-cinzel",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const cormorant = Cormorant_Garamond({
  variable: "--font-cormorant",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: "Interpres",
  description: "Medieval Latin OCR & Translation Pipeline",
  icons: {
    icon: "/favicon.png",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body
        className={`${cinzel.variable} ${cormorant.variable} antialiased`}
      >
        <DashboardLayout>
          {children}
        </DashboardLayout>
        <Toaster
          theme="dark"
          position="top-center"
          richColors
          toastOptions={{
            style: {
              background: '#1a1510',
              border: '1px solid #c9a227',
              color: '#f5f0e6',
              fontFamily: 'var(--font-cormorant)',
            },
            className: 'medieval-toast'
          }}
        />
      </body>
    </html>
  );
}
