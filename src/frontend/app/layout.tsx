import type { Metadata } from "next";
import { Cinzel, Cormorant_Garamond, Cardo } from "next/font/google";
import "./globals.css";
import DashboardLayout from "@/components/DashboardLayout";
import Providers from "./providers";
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

const cardo = Cardo({
  variable: "--font-manuscript",
  subsets: ["latin", "latin-ext"],
  weight: ["400", "700"],
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  title: "Interpres",
  icons: {
    icon: "/favicon.ico?v=5",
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
        className={`${cinzel.variable} ${cormorant.variable} ${cardo.variable} antialiased`}
      >
        <Providers>
          <DashboardLayout>
            {children}
          </DashboardLayout>
        </Providers>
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
              fontSize: '15px',
              padding: '16px 20px',
            },
            descriptionClassName: 'toast-description',
            className: 'medieval-toast'
          }}
        />
      </body>
    </html>
  );
}
