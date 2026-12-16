import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { BenchmarkPage } from "./pages/BenchmarkPage";
import { ConcentrationPage } from "./pages/ConcentrationPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ParityPage } from "./pages/ParityPage";
import { QualityPage } from "./pages/QualityPage";
import { SeparationPage } from "./pages/SeparationPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30_000,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/benchmark" element={<BenchmarkPage />} />
            <Route path="/separation" element={<SeparationPage />} />
            <Route path="/parity" element={<ParityPage />} />
            <Route path="/concentration" element={<ConcentrationPage />} />
            <Route path="/quality" element={<QualityPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
