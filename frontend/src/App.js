import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import { AuthProvider } from "@/context/AuthContext";
import { ProtectedRoute, HomeRedirect } from "@/components/ProtectedRoute";
import AuthPage from "@/pages/AuthPage";
import BuyerLayout from "@/pages/buyer/BuyerLayout";
import BuyerHomePage from "@/pages/buyer/BuyerHomePage";
import SellerPage from "@/pages/buyer/SellerPage";
import CartPage from "@/pages/buyer/CartPage";
import PaymentPage from "@/pages/buyer/PaymentPage";
import OrdersPage from "@/pages/buyer/OrdersPage";
import OrderTrackingPage from "@/pages/buyer/OrderTrackingPage";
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
          <Route path="/buyer" element={guard("buyer", <BuyerLayout />)}>
            <Route index element={<BuyerHomePage />} />
            <Route path="shop/:sellerId" element={<SellerPage />} />
            <Route path="cart" element={<CartPage />} />
            <Route path="pay/:paymentId" element={<PaymentPage />} />
            <Route path="orders" element={<OrdersPage />} />
            <Route path="orders/:orderId" element={<OrderTrackingPage />} />
          </Route>
          <Route path="/seller" element={guard("seller", <SellerDashboard />)} />
          <Route path="/delivery" element={guard("delivery_partner", <DeliveryDashboard />)} />
          <Route path="/admin" element={<HomeRedirect />} />
          <Route path="/admin/:section" element={guard("admin", <AdminLayout />)} />
          <Route path="/admin/:section/:itemId" element={guard("admin", <AdminLayout />)} />
          <Route path="*" element={<HomeRedirect />} />
        </Routes>
      </BrowserRouter>
      <Toaster position="top-center" />
    </AuthProvider>
  );
}

export default App;
