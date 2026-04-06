import { lazy, Suspense } from "react";
import { createBrowserRouter, Navigate } from "react-router-dom";
import { RootLayout } from "@/components/shared/RootLayout";
import { ProtectedRoute } from "@/features/auth/ProtectedRoute";

const LoginPage = lazy(() => import("@/features/auth/LoginPage"));
const AuthCallbackPage = lazy(() => import("@/features/auth/AuthCallbackPage"));
const DashboardPage = lazy(() => import("@/features/topics/DashboardPage"));
const TopicWorkspacePage = lazy(() => import("@/features/topics/TopicWorkspacePage"));
const AdminPage = lazy(() => import("@/features/admin/AdminPage"));
const ForbiddenPage = lazy(() => import("@/features/auth/ForbiddenPage"));

function SuspenseWrap({ children }: { children: React.ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center font-display text-2xl text-ink">
          Loading…
        </div>
      }
    >
      {children}
    </Suspense>
  );
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <RootLayout />,
    children: [
      { index: true, element: <Navigate to="/app" replace /> },
      {
        path: "login",
        element: (
          <SuspenseWrap>
            <LoginPage />
          </SuspenseWrap>
        ),
      },
      {
        path: "auth/callback",
        element: (
          <SuspenseWrap>
            <AuthCallbackPage />
          </SuspenseWrap>
        ),
      },
      {
        path: "forbidden",
        element: (
          <SuspenseWrap>
            <ForbiddenPage />
          </SuspenseWrap>
        ),
      },
      {
        path: "app",
        element: (
          <ProtectedRoute>
            <SuspenseWrap>
              <DashboardPage />
            </SuspenseWrap>
          </ProtectedRoute>
        ),
      },
      {
        path: "topics/:topicId",
        element: (
          <ProtectedRoute>
            <SuspenseWrap>
              <TopicWorkspacePage />
            </SuspenseWrap>
          </ProtectedRoute>
        ),
      },
      {
        path: "admin",
        element: (
          <ProtectedRoute>
            <SuspenseWrap>
              <AdminPage />
            </SuspenseWrap>
          </ProtectedRoute>
        ),
      },
      { path: "*", element: <Navigate to="/app" replace /> },
    ],
  },
]);
