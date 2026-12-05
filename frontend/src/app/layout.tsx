import type { Metadata, Viewport } from "next";
import { Barlow_Condensed, Inter } from "next/font/google";
import { BRAND } from "@/shared/brand";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const display = Barlow_Condensed({ variable: "--font-display-face", subsets: ["latin"], weight: ["600", "700", "800"], style: ["normal", "italic"] });

// Static metadata and assets only (M9.3): link previews must work without JavaScript, the API or Gemini. Icons come
// from the file conventions in this folder (favicon.ico, icon.svg, apple-icon.png); the preview image is public/og.png.
const TITLE = `${BRAND.name} — ${BRAND.tagline}`;
const PREVIEW = { url: "/og.png", width: 1200, height: 630, alt: `${BRAND.name}: same match, different fans, different needs. Personalised cricket intelligence: track, understand, analyse.` };

export const metadata: Metadata = {
  metadataBase: new URL(BRAND.url),
  applicationName: BRAND.name,
  title: { default: TITLE, template: `%s · ${BRAND.name}` },
  description: BRAND.social,
  openGraph: { type: "website", siteName: BRAND.name, title: TITLE, description: BRAND.social, url: "/", images: [PREVIEW] },
  twitter: { card: "summary_large_image", title: TITLE, description: BRAND.social, images: [PREVIEW] },
};

export const viewport: Viewport = { themeColor: "#07090d" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${display.variable} h-full antialiased`}>
      <body className="min-h-full">{children}</body>
    </html>
  );
}
