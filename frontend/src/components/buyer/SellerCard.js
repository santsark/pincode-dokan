import { Link } from "react-router-dom";
import { Star, Store } from "lucide-react";
import { fileUrl } from "@/lib/api";
import { t } from "@/translations/strings";

export const OpenBadge = ({ open, testId }) => (
  <span data-testid={testId} className={`pd-badge border ${open ? "bg-[#ECFDF5] text-[#065F46] border-[#A7F3D0]" : "bg-[var(--pd-subtle)] text-[var(--pd-muted)] border-[var(--pd-border)]"}`}>
    {open ? t.buyer.open : t.buyer.closed}
  </span>
);

export const ShopThumb = ({ photo, size = "h-16 w-16" }) => (
  <div className={`${size} shrink-0 rounded-xl overflow-hidden bg-[var(--pd-subtle)] grid place-items-center text-[var(--pd-brand)]`}>
    {photo ? <img src={fileUrl(photo)} alt="" className="h-full w-full object-cover" /> : <Store size={22} />}
  </div>
);

export const SellerCard = ({ s }) => (
  <li>
    <Link to={`/buyer/shop/${s.seller_id}`} data-testid={`seller-card-${s.seller_id}`}
      className="pd-card flex items-center gap-3 hover:border-[var(--pd-brand)] transition-colors">
      <ShopThumb photo={s.shop_photo} />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="font-heading font-semibold truncate">{s.shop_name}</p>
        <p className="text-xs text-[var(--pd-muted)] truncate">{s.category} · {s.opening_time}–{s.closing_time} · {s.product_count} {t.buyer.products}</p>
        <div className="flex items-center gap-2">
          <OpenBadge open={s.is_open} testId={`seller-open-badge-${s.seller_id}`} />
          <span data-testid={`seller-rating-${s.seller_id}`} className="inline-flex items-center gap-1 text-xs text-[var(--pd-muted)]">
            <Star size={12} className="text-[#D97706]" />{s.rating ?? t.buyer.ratingNew}
          </span>
        </div>
      </div>
    </Link>
  </li>
);
