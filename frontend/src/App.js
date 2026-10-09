import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider } from "@/context/AuthContext";
import { ProtectedRoute, HomeRedirect } from "@/components/ProtectedRoute";
import AuthPage from "@/pages/AuthPage";
import BuyerHome from "@/pages/BuyerHome";
import SellerDashboard from "@/pages/SellerDashboard";
import DeliveryDashboard from "@/pages/DeliveryDashboard";
import AdminLayout from "@/pages/AdminLayout";

const guard = (role, el) => <ProtectedRoute role={role}>{el}</ProtectedRoute>;

function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route path="/login" element={<AuthPage />} />
          <Route path="/signup" element={<AuthPage />} />
          <Route path="/buyer" element={guard("buyer", <BuyerHome />)} />
          <Route path="/seller" element={guard("seller", <SellerDashboard />)} />
          <Route path="/delivery" element={guard("delivery_partner", <DeliveryDashboard />)} />
          <Route path="/admin" element={<HomeRedirect />} />
          <Route path="/admin/:section" element={guard("admin", <AdminLayout />)} />
          <Route path="*" element={<HomeRedirect />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-center" />
    </AuthProvider>
  );
}

export default App;
