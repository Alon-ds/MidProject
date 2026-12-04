import { Route, Routes } from "react-router-dom";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import { Layout } from "./components/Layout";
import { AppealsPage } from "./pages/AppealsPage";
import { AuthCallbackPage } from "./pages/AuthCallbackPage";
import { BookingPage } from "./pages/BookingPage";
import { ChatPage } from "./pages/ChatPage";
import { GateCameraPage } from "./pages/GateCameraPage";
import { HostPage } from "./pages/HostPage";
import { LoginPage } from "./pages/LoginPage";
import { MyBookingsPage } from "./pages/MyBookingsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RoutinesPage } from "./pages/RoutinesPage";
import { SearchPage } from "./pages/SearchPage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/auth/callback" element={<AuthCallbackPage />} />
      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<SearchPage />} />
        <Route path="/book" element={<BookingPage />} />
        <Route path="/bookings" element={<MyBookingsPage />} />
        <Route path="/routines" element={<RoutinesPage />} />
        <Route path="/host" element={<HostPage />} />
        <Route path="/host/camera" element={<GateCameraPage />} />
        <Route path="/chat" element={<ChatPage />} />
        <Route path="/appeals" element={<AppealsPage />} />
        <Route path="/profile" element={<ProfilePage />} />
      </Route>
    </Routes>
  );
}
