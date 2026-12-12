import type { Metadata } from "next";
import { Bricolage_Grotesque, Hanken_Grotesk, JetBrains_Mono } from "next/font/google";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import { Rail } from "@/components/Rail";
import { ScenarioProvider } from "@/components/scenario";

const hanken = Hanken_Grotesk({ subsets: ["latin"], variable: "--font-hanken", display: "swap" });
const bricolage = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-bricolage", display: "swap" });
const jetbrains = JetBrains_Mono({ subsets: ["latin"], weight: ["500", "600", "700"], variable: "--font-jetbrains", display: "swap" });

export const metadata: Metadata = {
  title: "Emergency Mobility Relay",
  description: "Flood impact on hospital access and local vehicle allocation for Hyderabad, Sindh. A planning demonstrator.",
  openGraph: {
    title: "Emergency Mobility Relay",
    description: "Who loses hospital access when roads flood, and how many people can local vehicles still bring to a hospital? A planning demonstrator for Hyderabad, Sindh.",
    type: "website",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${hanken.variable} ${bricolage.variable} ${jetbrains.variable}`}>
      <body>
        <ScenarioProvider>
          <div className="app">
            <Rail />
            <main className="main" id="main">{children}</main>
          </div>
        </ScenarioProvider>
      </body>
    </html>
  );
}
