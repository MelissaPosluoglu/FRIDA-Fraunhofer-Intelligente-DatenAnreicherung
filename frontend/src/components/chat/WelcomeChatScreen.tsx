// src/components/chat/WelcomeChatScreen.tsx
import { useChatMessage } from "@/hooks/chat/useChatHook";

// ─── PREDEFINED USE CASES ────────────────────────────────────────────────────────
// Each section has a title, icon, and a list of sample prompts.
// These help users quickly try out FRIDA's functionality.
export const use_cases: { title: string; icon: string; items: string[] }[] = [
  {
    title: "Medizintechnik Regulierung",
    icon: "/images/letters.png",
    items: [
    "Gib mir alle Warning Letters für Issuing Office Center for Tobacco Products mit Letter Issue Date last 30 days. Lasse die anderen Felder empty.",
    "Zeige Warning Letters der Office of Regulatory Affairs aus den letzten 30 Tagen. Lass alle anderen Filter leer.",
    "Erstelle bitte einen Scraping-Job Namens Stupro für die: URL: https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and- activities/warning-letters Intervall: 1 Stunde . Ausgabeformat: screenshot"
    ],
  },
  {
    title: "Job-Erstellung",
    icon: "/images/feature1.png",
    items: [
      "Erstelle einen Scraping-Job namens fda-device-labeling-creation. Projekt: Medizinprodukte. Label: fda-labeling. URL: https://www.fda.gov/medical-devices/overview-device-regulation/device-labeling. Intervall: 6h. Ausgabe: html.",
      "Erstelle einen Job fda-warning-letters-daily. Projekt: MedTech. Label: fda-warnings. URL: https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/warning-letters. Intervall: 24h. Ausgabe: html.",
      "Erstelle einen Job wucher-daily-deals. Projekt: RentalCars. Label: wucher. URL: https://www.wucherpfennig.de/. Intervall: 12h. Ausgabe: html.",
    ],
  },
  {
    title: "Mietwagen Search",
    icon: "/images/mietwagen.png",
    items: [
      "Suche bei Sixt nach einem Auto - Abholung: Berlin Hauptbahnhof am 2025-09-15  - Rückgabe: 2025-09-18 ",
      "Bei Europcar Angebote prüfen für ein Auto - Abholung: München Flughafen am 20.11.2025  - Rückgabe: 28.11.2025",
      "Suche bei Sixt (URL: https://www.sixt.de/) . Abholung: Hamburg Hbf am 05.10.2025 , Rückgabe: 07.10.2025",
    ],
  },
  {
    title: "Allgemeiner Chatbot",
    icon: "/images/general.png",
    items: [
      "Erkläre kurz (2–3 Sätze): Was ist der Unterschied zwischen Machine Learning und Deep Learning?",
      "Formuliere eine kurze, höfliche E-Mail auf Deutsch, um einen Termin auf nächste Woche zu verschieben.",
      "Sobald ich ein PDF anhänge: Extrahiere alle Rechnungsbeträge mit Datum, Empfänger und Währung als Tabelle.",
    ],
  },
];

// ─── COMPONENT ──────────────────────────────────────────────────────────────────
export default function WelcomeChatScreen({
  chatId,
  onPick,
}: {
  chatId?: string;
  /** Optional: if provided, we call this instead of sending directly */
  onPick?: (text: string) => void;
}) {
  const safeChatId = chatId ?? "";
  const { sendMessage, isLoading } = useChatMessage({ chatId: safeChatId });

  // Handler when user picks a use-case example
  const handlePick = (text: string) => {
    if (onPick) return onPick(text); // If parent provided custom handler, use that
    if (!chatId || isLoading) return; // Ignore if no chat context or still loading
    sendMessage(text.trim()); // Send raw text to chat
  };

  return (
    <>
      <div className="flex-1 bg-white overflow-y-auto">
        {/* Main container with reduced top padding */}
        <div className="mx-auto w-full max-w-7xl px-3 pt-2">
          {/* Header with FRIDA logo + title */}
          <div className="flex flex-col items-center mb-2">
            <img
              src="/images/FRIDA.png"
              alt="FRIDA Logo"
              className="h-22 sm:h-24 md:h-26 w-auto mb-1 object-contain"
            />
            <span className="text-lg sm:text-xl font-semibold font-[Figtree] leading-none">
              FRIDA Use Cases
            </span>
          </div>

          {/* Use-cases grid: 2 per row on larger screens */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {use_cases.map((section, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition hover:shadow-md"
              >
                {/* Section header: icon + title */}
                <div className="flex items-center gap-3 mb-3">
                  <img
                    src={section.icon}
                    alt={`${section.title} Icon`}
                    className="h-17 w-17 object-contain bg-transparent"
                    onError={(e) =>
                      (e.currentTarget.src = "/images/default-user.png")
                    }
                  />
                  <h3 className="text-base font-semibold text-gray-900 leading-tight">
                    {section.title}
                  </h3>
                </div>

                {/* Buttons for each use-case example */}
                <div className="space-y-1.5">
                  {section.items.map((item, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => handlePick(item)}
                      disabled={isLoading}
                      className={`w-full inline-flex items-center rounded-lg border border-gray-200 bg-gray-50 px-3 py-1.5 text-sm leading-tight text-gray-700
                            hover:bg-gray-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gray-300 focus-visible:ring-offset-2
                            transition ${
                              isLoading
                                ? "opacity-60 cursor-not-allowed"
                                : "cursor-pointer"
                            }`}
                      role="button"
                      aria-disabled={isLoading}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ")
                          handlePick(item);
                      }}
                    >
                      „{item}“
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
