import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { AlertTriangle, ArrowLeft } from "lucide-react";

/**
 * Simple 404 page with brand logo, message, and a back-to-home button.
 */
export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-white dark:bg-gray-950 px-6 py-8 flex flex-col">
   {/* Top-left logo linking to home */}
      <div className="mb-12">
        <Link to="/">
          <img
            src="/images/logo.jpg"
            alt="FRIDA Logo"
            className="h-35 w-auto"
          />
        </Link>
      </div>

      {/* Centered 404 content */}
      <div className="flex flex-col items-center justify-center flex-1 text-center">
        <AlertTriangle className="h-16 w-16 text-teal-600 mb-4" />

        <h1 className="text-5xl font-extrabold text-teal-700 mb-2">404</h1>
        <h2 className="text-2xl font-semibold text-gray-800 dark:text-white mb-3">
          Seite nicht gefunden
        </h2>

        <p className="text-gray-600 dark:text-gray-300 mb-8 max-w-md">
          Diese Seite existiert nicht oder wurde verschoben. Bitte überprüfen
          Sie die URL oder kehren Sie zur Startseite zurück.
        </p>

       {/* Back to home CTA */}
        <Link to="/">
          <Button className="bg-teal-600 hover:bg-teal-700 text-white flex items-center gap-2 px-6 py-2 text-sm">
            <ArrowLeft className="h-4 w-4" />
            Zurück zur Startseite
          </Button>
        </Link>
      </div>
    </div>
  );
}
