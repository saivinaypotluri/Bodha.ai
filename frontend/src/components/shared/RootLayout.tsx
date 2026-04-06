import { Outlet } from "react-router-dom";

export function RootLayout() {
  return (
    <div className="min-h-full bg-cream">
      <Outlet />
    </div>
  );
}
