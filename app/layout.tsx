import type { Metadata } from "next";
import { Archivo_Black, Inter, Space_Mono } from "next/font/google";
import "./legacy/style.css";
import "./legacy/seasonal-home.css";
import Script from "next/script";
import AnalyticsConsent from "@/components/AnalyticsConsent";
import { FUNDING_CHOICES_SRC, IS_PREPROD, SITE_URL } from "@/lib/site";
import "./globals.css";

const archivo = Archivo_Black({ weight: "400", subsets: ["latin"], variable: "--font-archivo", display: "swap" });
const spaceMono = Space_Mono({ weight: ["400", "700"], subsets: ["latin"], variable: "--font-space-mono", display: "swap" });
const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: { default: "RidersFanatics — pro riders' setups, results & standings", template: "%s | RidersFanatics" },
  description: "Equipment setups, results and standings of pro riders: UCI MTB World Cup DH and more.",
  openGraph: { siteName: "RidersFanatics", images: ["/img/og-default.png"], type: "website" },
  twitter: { card: "summary_large_image" },
  robots: IS_PREPROD ? { index: false, follow: false, noarchive: true } : undefined,
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${archivo.variable} ${spaceMono.variable} ${inter.variable}`}>
      <body>
        {children}
        {!IS_PREPROD && (
          <>
            <Script id="fc-bootstrap" strategy="beforeInteractive">{`window.googlefc=window.googlefc||{};window.googlefc.callbackQueue=window.googlefc.callbackQueue||[];(function s(){if(window.frames.googlefcPresent)return;if(!document.body){setTimeout(s,0);return}var f=document.createElement("iframe");f.style="width:0;height:0;border:none;z-index:-1000;left:-1000px;top:-1000px;display:none;";f.name="googlefcPresent";document.body.appendChild(f)})();`}</Script>
            <Script src={FUNDING_CHOICES_SRC} strategy="afterInteractive" />
          </>
        )}
        <AnalyticsConsent />
      </body>
    </html>
  );
}
