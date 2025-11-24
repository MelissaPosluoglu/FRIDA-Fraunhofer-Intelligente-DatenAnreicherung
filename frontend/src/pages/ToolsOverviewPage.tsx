// src/pages/ToolsOverviewPage.tsx

import { useState, useEffect } from "react";
import { Link, useLocation } from "react-router-dom";
import { Menu } from "lucide-react";

export default function ToolsOverviewPage() {
  const location = useLocation();
  const BREAKPOINT = 1445.6;

  // Mobile/Desktop state
  const [menuOpen, setMenuOpen] = useState(false);
  const [isDesktop, setIsDesktop] = useState(window.innerWidth > BREAKPOINT);

  // Update on window resize → switch between desktop/mobile menu
  useEffect(() => {
    const onResize = () => setIsDesktop(window.innerWidth > BREAKPOINT);
    window.addEventListener("resize", onResize);
    return () => window.removeEventListener("resize", onResize);
  }, []);

  // Navigation links
  const links = [
    { to: "/tools", label: "Home" },
    { to: "/tools/overview", label: "Scraping-Übersicht" },
    { to: "/tools/configurator", label: "Konfigurator" },
  ];

  return (
    <div className="min-h-screen bg-white px-4 sm:px-6 md:px-20 py-16 font-['Figtree',sans-serif] text-gray-800">
      {/* ================= HEADER ================= */}
      <header className="mb-12">
        <div className="flex items-center justify-between">
          {/* Logo + Page title */}
          <div className="flex items-center space-x-4">
            <img
              src="/images/logo.jpg"
              alt="FRIDA Logo"
              className="h-20 w-auto"
            />
            <h1 className="text-4xl md:text-5xl font-bold text-[#3A9E8F]">
              FRIDA Tools
            </h1>
          </div>

          {isDesktop ? (
            // ===== Desktop navigation =====
            <nav className="flex items-center space-x-16 text-base md:text-2xl">
              {links.map(({ to, label }) => {
                const isActive = location.pathname === to;
                return (
                  <Link
                    key={to}
                    to={to}
                    className={`
                      relative px-2 py-1 uppercase tracking-wide font-medium whitespace-nowrap
                      ${
                        isActive
                          ? "text-teal-700"
                          : "text-gray-700 hover:text-teal-600"
                      }
                      transition-colors duration-200 group
                    `}
                  >
                    {label}
                    {/* Active underline highlight */}
                    <span
                      className={`
                        absolute bottom-0 left-0 h-0.5
                        ${
                          isActive
                            ? "w-full bg-teal-700"
                            : "w-0 bg-teal-500 group-hover:w-full"
                        }
                        transition-[width] duration-200
                      `}
                    />
                  </Link>
                );
              })}
            </nav>
          ) : (
            // ===== Mobile navigation =====
            <div className="relative">
              <button
                className="p-2 focus:outline-none"
                onClick={() => setMenuOpen((o) => !o)}
                aria-label="Toggle navigation"
              >
                <Menu className="h-6 w-6 text-[#3A9E8F]" />
              </button>

              {/* Dropdown when open */}
              {menuOpen && (
                <nav className="absolute top-full right-0 mt-2 w-56 bg-white border shadow-lg flex flex-col space-y-2 p-2 z-20">
                  {links.map(({ to, label }) => {
                    const isActive = location.pathname === to;
                    return (
                      <Link
                        key={to}
                        to={to}
                        onClick={() => setMenuOpen(false)}
                        className={`
                          block px-3 py-2 uppercase tracking-wide font-medium whitespace-nowrap
                          ${
                            isActive
                              ? "text-teal-700"
                              : "text-gray-700 hover:text-teal-600"
                          }
                          transition-colors duration-200
                        `}
                      >
                        {label}
                      </Link>
                    );
                  })}
                </nav>
              )}
            </div>
          )}
        </div>
      </header>

      {/* ================= BODY ================= */}
      <section className="space-y-12 max-w-3xl mx-auto mt-20">
        {/* 1) Scraping Overview info */}
        <div>
          <h2 className="text-3xl md:text-4xl font-semibold text-[#3A9E8F] mb-2">
            🗂️ Scraping-Übersicht
          </h2>
          <p className="text-gray-700 leading-relaxed">
            Im Frontendbereich der Scraping-Übersicht werden alle bestehenden
            Scraping-Pläne übersichtlich gelistet. Man erkennt Ziel-URLs sowie
            den Zeitstempel der letzten Ausführung und den Status (Erfolgreich/
            Fehlgeschlagen). Durch einen Klick gelangt man zur Detailansicht
            jeder Scraping-Aufgabe, um zum Beispiel Ausführungsdauer,
            extrahierte Felder und angewendete Filterregeln einzusehen.
          </p>
        </div>

        {/* 3) Job Configurator info */}
        <div>
          <h2 className="text-3xl md:text-4xl font-semibold text-[#3A9E8F] mb-2">
            ⚙️ Konfigurator für Scraping-Jobs
          </h2>
          <p className="text-gray-700 leading-relaxed">
            Der Konfigurator für Scraping-Jobs erlaubt das Erstellen, Speichern
            und Automatisieren eigener Scraping-Aufgaben. Man legt fest:
          </p>
          <ul className="list-disc list-inside ml-4 text-gray-700 leading-relaxed space-y-1 mt-2">
            <li>Die Ziel-URL(s) für den Scraping-Job</li>
            <li>
              Die Ausführungsfrequenz (einmalig, intervallbasiert oder
              zeitgesteuert)
            </li>
            <li>
              Welche Datenfelder extrahiert werden sollen (z. B. Überschriften,
              Preise)
            </li>
            <li>
              Optionale Filter- und Formatierungsregeln für spezifische
              Anforderungen
            </li>
          </ul>
          <p className="mt-2 text-gray-700 leading-relaxed">
            Nach dem Speichern erhält man eine Vorschau des geplanten Jobs und
            kann ihn jederzeit anpassen oder klonen, um maximale Kontrolle über
            die Scraping-Konfiguration zu behalten.
          </p>
        </div>
      </section>
    </div>
  );
}
