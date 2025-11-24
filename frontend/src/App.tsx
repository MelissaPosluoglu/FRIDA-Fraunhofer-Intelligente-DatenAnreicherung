// src/App.tsx
import { BrowserRouter as Router, Routes, Route } from "react-router-dom";
import { Toaster } from "sonner";

import Login from "./pages/Login";
import RedirectIfAuthenticated from "./components/auth/RedirectIfAuthenticated";
import PageNotFound from "./pages/PageNotFound";
import LandingPage from "@/pages/LandingPage";
import ProtectedRoute from "./components/auth/ProtectedRoute";
import Chat from "./pages/ChatPage";
import ChatLayout from "./components/chat/ChatLayout";
import MedTechPage from "./pages/MedTechPage";
import ToolsOverviewPage from "./pages/ToolsOverviewPage";
import ToolsConfiguratorPage from "./pages/ToolsConfiguratorPage";
import ScrapingOverviewPage from "./pages/ScrapingOverviewPage.tsx";
import FDAScraperPage from "./pages/FDAScraperPage";
import ChatIndexPage from "./pages/ChatIndexPage.tsx";

function App() {
  return (
    <>
      <Toaster
        richColors
        position="top-center"
        toastOptions={{
          className:
            "w-[720px] max-w-[92vw] sm:w-[560px] sm:max-w-[95vw] border-l-4 border-teal-500 bg-white shadow-lg rounded-lg p-4 flex space-x-4",
          duration: 3000,
          style: { fontFamily: "inter, sans-serif" },
        }}
      />

      <Router>
        <Routes>
          {/* Landing Page */}
          <Route path="/" element={<LandingPage />} />

          {/* Login page (redirect if already authenticated) */}
          <Route
            path="/login"
            element={
              <RedirectIfAuthenticated>
                <Login />
              </RedirectIfAuthenticated>
            }
          />

          {/* Tools overview */}
          <Route
            path="/tools"
            element={
              <ProtectedRoute>
                <ToolsOverviewPage />
              </ProtectedRoute>
            }
          />
          {/* Scraping overview */}
          <Route
            path="/tools/overview"
            element={
              <ProtectedRoute>
                <ScrapingOverviewPage />
              </ProtectedRoute>
            }
          />

          {/* Scraping job configurator */}
          <Route
            path="/tools/configurator"
            element={<ToolsConfiguratorPage />}
          />

          {/* Chat section */}
          {/* ChatLayout wraps all /chatPage routes and includes sidebar & profile widget */}
          <Route
            path="/chatPage"
            element={
              <ProtectedRoute>
                <ChatLayout />
              </ProtectedRoute>
            }
          >
            {/* Default: show welcome screen if no chatId */}
            <Route index element={<ChatIndexPage />} />
            {/* Chat detail page with chatId param */}
            <Route path=":chatId" element={<Chat />} />
          </Route>

          {/* MedTech page */}
          <Route
            path="/medtech"
            element={
              <ProtectedRoute>
                <MedTechPage />
              </ProtectedRoute>
            }
          />

          {/* FDA scraper page */}
          <Route
            path="/tools/fda-scraper"
            element={
              <ProtectedRoute>
                <FDAScraperPage />
              </ProtectedRoute>
            }
          />

          {/* 404 */}
          <Route path="*" element={<PageNotFound />} />
        </Routes>
      </Router>
    </>
  );
}

export default App;
