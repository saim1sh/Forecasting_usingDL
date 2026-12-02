import { Geist, Geist_Mono } from "next/font/google";
import { ThemeProvider } from "@/components/theme-provider";
import { SiteHeader } from "@/components/site-header";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata = {
  title: "Forecast — E-commerce Sales Forecasting",
  description: "Upload order history, choose your settings, and explore sales forecasts in one simple workspace.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className={`${geistSans.variable} ${geistMono.variable} min-h-screen antialiased`}>
        <ThemeProvider>
          <a href="#main-content" className="sr-only z-50 rounded-md bg-primary px-4 py-2 text-primary-foreground focus:not-sr-only focus:absolute focus:left-4 focus:top-4">Skip to content</a>
          <SiteHeader />
          {children}
          <footer className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-2 px-5 pb-8 pt-7 text-xs text-muted-foreground sm:px-8">
            <p>E-commerce Sales Forecasting · Academic project</p>
            <p>ANN / LSTM / GRU</p>
          </footer>
        </ThemeProvider>
      </body>
    </html>
  );
}
