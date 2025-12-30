import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";
import Header from "@/components/layout/header";
import Footer from "@/components/layout/footer";
import TokenValidator from "@/components/auth/token-validator";
import { Toaster } from "sonner";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "스쿨픽 교사용 - 고교학점제 교사 관리 플랫폼",
  description: "고교학점제 도입에 따른 교사들을 위한 통합 관리 플랫폼",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ko">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased min-h-screen bg-godding-bg-primary flex flex-col`}
      >
        <TokenValidator />
        <Header />
        <main className="flex-1">
          {children}
        </main>
        <Footer />
        <Toaster richColors closeButton />
      </body>
    </html>
  );
}
