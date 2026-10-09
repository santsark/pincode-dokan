import { Package, ClipboardList } from "lucide-react";
import { RoleDashboard } from "@/components/RoleDashboard";
import { EmptyState } from "@/components/EmptyState";
import { t } from "@/translations/strings";

export default function SellerDashboard() {
  const s = t.seller;
  return (
    <RoleDashboard endpoint="/seller/dashboard" prefix="seller" title={s.title} pincodeLabel={s.servedPincodes} noneText={s.none}
      tabs={[
        { value: "products", label: s.products, content: <EmptyState testId="seller-empty-products-state" icon={Package} title={s.productsEmpty} body={s.productsBody} /> },
        { value: "orders", label: s.orders, content: <EmptyState testId="seller-empty-orders-state" icon={ClipboardList} title={s.ordersEmpty} body={s.ordersBody} /> },
      ]} />
  );
}
