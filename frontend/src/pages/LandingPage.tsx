import { UserProfileWidget } from "@/components/ui/UserProfileWidget";
import { useState } from "react";

// Two team member shapes (student vs. Fraunhofer staff)
interface FridaMember {
  name: string;
  matrikelnummer: string;
  email: string;
}

interface FraunhoferMember {
  name: string;
  title: string;
  email: string;
}

// Two team member shapes (student vs. Fraunhofer staff)
type TeamMember = FridaMember | FraunhoferMember;

export default function LandingPage() {
   // Static demo data for the FRIDA student team
  const fridaTeam: FridaMember[] = [
    {
      name: "Faris Uhlig",
      matrikelnummer: "123456",
      email: "st149640@stud.uni-stuttgart.de",
    },
    {
      name: "Melissa Posluoglu",
      matrikelnummer: "3660492",
      email: "st182468@stud.uni-stuttgart.de",
    },
    {
      name: "Friedrich Pauly",
      matrikelnummer: "234567",
      email: "st184294@stud.uni-stuttgart.de",
    },
    {
      name: "Gülsen Uzunoglu",
      matrikelnummer: "3682917",
      email: "st183604@stud.uni-stuttgart.de",
    },
    {
      name: "Hristo Baldzhiyski",
      matrikelnummer: "456789",
      email: "st187553@stud.uni-stuttgart.de",
    },
    {
      name: "Jessica Belovs",
      matrikelnummer: "678901",
      email: "st185387@stud.uni-stuttgart.de",
    },
    {
      name: "Leonidas Katsaitis",
      matrikelnummer: "789012",
      email: "st108535@stud.uni-stuttgart.de",
    },
    {
      name: "Elia Heilig",
      matrikelnummer: "890123",
      email: "st151802@stud.uni-stuttgart.de",
    },
  ];

  // Static demo data for the Fraunhofer staff
  const fraunhoferTeam: FraunhoferMember[] = [
    {
      name: "Jannik Burkhardt",
      title: "Projektleitung",
      email: "jannik.burkhardt@iao.fraunhofer.de",
    },
    {
      name: "Tobias Krause",
      title: "Projektleitung",
      email: "tobias.krause@iao.fraunhofer.de",
    },
    {
      name: "Felix Scheerer",
      title: "Projektleitung",
      email: "felix.scheerer@iao.fraunhofer.de",
    },
    {
      name: "Jens Drawehn",
      title: "Projektleitung",
      email: "jens.drawehn@iao.fraunhofer.de",
    },
  ];

    // Simple tab state: which team to show (or none)
  const [activeTab, setActiveTab] = useState<"frida" | "fraunhofer" | null>(
    null
  );

  // Toggle logic (click again to close)
  const toggleTab = (tab: "frida" | "fraunhofer") => {
    setActiveTab((current) => (current === tab ? null : tab));
  };

  // Pick current list based on selected tab
  const teamMembers: TeamMember[] =
    activeTab === "frida" ? fridaTeam : fraunhoferTeam;

  return (
    // Page wrapper with custom font + light theme
    <section className="min-h-screen bg-white text-gray-900 font-['Figtree',sans-serif]">
      {/* --- Header --- */}
      <header className="flex justify-between items-start p-6 md:px-20">
        <img
          src="/images/logo.jpg"
          alt="FRIDA Logo"
          className="w-48 md:w-60 mt-4"
        />
        <UserProfileWidget />
      </header>

      {/* --- Intro Section --- */}
      <div className="text-center px-6 md:px-25 mt-19">
        <h2 className="text-4xl md:text-8xl font-semibold">
          Introducing <span className="text-[#3A9E8F] font-bold">FRIDA</span>
        </h2>
      </div>

      {/* --- Hero Section --- */}
      <div className="flex flex-col md:flex-row items-center justify-between px-5 md:px-20 mt-55 gap-2">
        <div className="flex-1 text-left md:pl-25 md:pr-4 mt-18">
          <h1 className="text-5xl md:text-6xl font-semibold text-black leading-snug drop-shadow-[0_6px_6px_rgba(0,0,0,0.35)]">
            Extrahiere Daten.
            <br />
            Schnell. Einfach. Präzise.
          </h1>
          <p className="mt-6 text-2xl text-gray-700 drop-shadow-[0_3px_3px_rgba(0,0,0,0.25)]">
            Lade dein Dokument hoch, und{" "}
            <span className="text-[#3A9E8F] font-medium">FRIDA</span> macht den
            Rest
          </p>
        </div>
        <div className="flex-1">
          <img
            src="/images/extraktion.png"
            alt="Datei Upload Illustration"
            className="w-full max-w-md mx-auto"
          />
        </div>
      </div>

      {/* --- Features Section --- */}
      <div className="px-6 md:px-40 mt-35 pt-32">
        <div
          className="mx-auto w-full h-[3px] bg-[#3A9E8F] mb-20
                 drop-shadow-[0_3px_3px_rgba(0,0,0,0.25)]"
        ></div>
        <div className="flex flex-col md:flex-row justify-center items-start gap-24">
          {["feature1", "feature2", "feature3"].map((key, i) => (
            <div
              key={i}
              className="flex-1 flex flex-col items-center text-center px-6"
            >
              <img
                src={`/images/${key}.png`}
                alt="icon"
                className="h-36 mb-8"
              />
              <h3 className="font-bold text-2xl md:text-3xl">
                {key === "feature1"
                  ? "Unterstützt viele Formate"
                  : key === "feature2"
                  ? "KI-gestützt"
                  : "Strukturierte Ausgabe"}
              </h3>
              <p className="text-gray-600 mt-2 text-base max-w-md">
                {key === "feature1"
                  ? "PDF, Word, Excel und mehr"
                  : key === "feature2"
                  ? "Versteht auch komplexe und unstrukturierte Dokumente"
                  : "Klar aufbereitete Ergebnisse als Tabelle, JSON oder PDF"}
              </p>
            </div>
          ))}
        </div>
      </div>

      {/* --- Idea Behind FRIDA Section --- */}
      <footer className="mt-40 bg-[#3A9E8F] text-white px-6 py-16 md:px-20 text-center">
        <h4 className="text-2xl font-bold mb-8">Idee hinter FRIDA</h4>
        <p className="text-base max-w-6xl mx-auto">
          FRIDA basiert auf den neuesten Erkenntnissen der angewandten
          Forschung. FRIDA wurde entwickelt, um die Brücke zwischen Forschung
          und Praxis zu schlagen – mit dem Ziel, KI-gestützte Datenextraktion
          für Unternehmen jeder Größe zugänglich zu machen. Dabei orientieren
          wir uns an den Prinzipien und Standards der Fraunhofer-Gesellschaft:
          wissenschaftlich fundiert, praxisnah und innovativ.
        </p>
      </footer>

      {/* --- Team Section --- */}
      <section className="bg-[#3A9E8F] text-white px-6 py-2 md:px-20 text-center">
        <h4 className="text-2xl font-bold mb-8">Unser Team</h4>

        {/* --- Team Tabs --- */}
        <div className="flex justify-center gap-4 mb-8">
          {["frida", "fraunhofer"].map((tab) => (
            <button
              key={tab}
              onClick={() => toggleTab(tab as "frida" | "fraunhofer")}
              className={`px-6 py-2 rounded-full font-medium transition-all ${
                activeTab === tab
                  ? "bg-white text-[#3A9E8F] shadow"
                  : "border border-white text-white hover:bg-white hover:text-[#3A9E8F]"
              }`}
            >
              {tab === "frida" ? "FRIDA-Team" : "Fraunhofer-Team"}
            </button>
          ))}
        </div>

        {/* --- Team Cards --- */}
        {activeTab && (
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-8 text-left mt-1">
            {teamMembers.map((person, i) => (
              <div
                key={i}
                className="group bg-[#3A9E8F] border border-[#2e8c7f] rounded-2xl p-6 shadow-md transition-all duration-300 hover:bg-white"
              >
                <p className="text-lg font-semibold mb-1 group-hover:text-[#3A9E8F]">
                  {person.name}
                </p>
                <p className="text-sm mb-2 group-hover:text-[#3A9E8F]">
                  {"matrikelnummer" in person
                    ? `Matrikelnummer: ${
                        (person as FridaMember).matrikelnummer
                      }`
                    : (person as FraunhoferMember).title}
                </p>
                <a
                  href={`mailto:${person.email}`}
                  className="inline-flex items-center text-sm underline transition-colors duration-200 group-hover:text-[#2e8c7f]"
                >
                  <span className="mr-1">📧</span>
                  {person.email}
                </a>
              </div>
            ))}
          </div>
        )}

        {/* --- Footer with Logo and Address --- */}
        <footer className="bg-[#3A9E8F] text-white py-10">
          <div className="container mx-auto text-center space-y-4">
            <a
              href="https://www.stuttgart.fraunhofer.de/"
              target="_blank"
              rel="noopener noreferrer"
              className="flex flex-col items-center justify-center text-white mt-1"
            >
              <img
                src="/images/fraunhofer-logo.png"
                alt="Fraunhofer Stuttgart"
                className="h-20 transition-transform duration-300 hover:scale-110 rounded shadow-[0_10px_20px_rgba(0,0,0,0.45)] border border-white"
              />
              <p className="mt-4 text-sm text-white text-center leading-snug">
                Fraunhofer-Institutszentrum Stuttgart
                <br />
                Nobelstraße 12
                <br />
                70569 Stuttgart
              </p>
            </a>
          </div>
        </footer>
      </section>
    </section>
  );
}
