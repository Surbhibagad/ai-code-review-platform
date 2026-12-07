import { Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { useTheme } from "./hooks/useTheme";
import { CodeReviewPage } from "./pages/CodeReviewPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DebuggerPage } from "./pages/DebuggerPage";
import { ReviewDetailPage } from "./pages/ReviewDetailPage";
import { ReviewHistoryPage } from "./pages/ReviewHistoryPage";
import { TestGeneratorPage } from "./pages/TestGeneratorPage";

export function App() {
  const { theme, toggleTheme } = useTheme();

  return (
    <Layout theme={theme} onToggleTheme={toggleTheme}>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/review" element={<CodeReviewPage theme={theme} />} />
        <Route path="/debug" element={<DebuggerPage theme={theme} />} />
        <Route path="/tests" element={<TestGeneratorPage theme={theme} />} />
        <Route path="/history" element={<ReviewHistoryPage />} />
        <Route path="/reviews/:reviewId" element={<ReviewDetailPage theme={theme} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

export default App;
