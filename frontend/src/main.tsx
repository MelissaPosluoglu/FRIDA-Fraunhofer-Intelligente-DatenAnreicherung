// main.tsx / index.tsx
import { StrictMode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.tsx";

// React Query client instance (manages caching, fetching, mutations)
const queryClient = new QueryClient();
// Toggle for showing React Query Devtools (set via VITE_SHOW_DEVTOOLS env var)
const showDevtools = import.meta.env.VITE_SHOW_DEVTOOLS === "true";

// Mount React app into #root element
createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {/* Provide React Query client to the whole app */}
    <QueryClientProvider client={queryClient}>
      {/* Show devtools only if flag is enabled */}
      {showDevtools && <ReactQueryDevtools initialIsOpen={false} />}
      {/* Main application component */}
      <App />
    </QueryClientProvider>
  </StrictMode>
);
