# Parar Dokan — PRD

## Original problem statement
We are building "Parar Dokan" a hyperlocal marketplace web app for India. Local sellers list products; buyers see only sellers who serve their pincode; gig delivery partners pick up and deliver orders; an admin team approves users and runs operations. We will build in phases. In this phase, build ONLY the foundation: mobile-first (375px), English strings in a single translations file, INR formatting. 1) Auth with four roles (buyer, seller, delivery_partner, admin), mobile (10-digit Indian) + password, email optional, role chosen at sign-up, admin seeded, backend role enforcement. 2) Account status for sellers/DPs: pending_approval, approved, rejected, suspended; buyers active; admin can suspend any user. 3) Pincode master (pincode, area name, city, state, is_active), 8 Kolkata pincodes seeded (700089, 700055, 700048, 700067 + placeholders), validated everywhere. 4) Per-role dashboards with placeholder sections. 5) Settings: platform_commission_percent (10), delivery_fee per pincode (₹30). No product/cart/order/payment yet.

## User choices
- 4 extra real nearby Kolkata pincodes as placeholders
- Seller/DP may optionally pick served pincodes at sign-up
- 7-day sessions
- Non-approved sellers/DPs log in and see dashboard with status banner only

## Architecture
- Backend: FastAPI (`server.py` routes + seeds, `core.py` db/models/auth/role guards/validators), MongoDB, JWT (7 days, Bearer), bcrypt, login lockout (5 fails / 15 min)
- Frontend: React + react-router, `translations/strings.js`, `lib/api.js` (axios, formatINR), AuthContext, role-guarded routes

## Data model
- users: name, mobile (unique), email (optional, unique), password_hash, role, status (buyer: active/suspended; seller/DP: pending_approval/approved/rejected/suspended; admin: active), pincodes[], selected_pincode (buyer), created_at, updated_at
- pincodes: pincode (unique), area_name, city, state, is_active
- settings: {key:"platform", platform_commission_percent:10, default_delivery_fee:30}
- delivery_fees: pincode (unique), fee (₹30)
- login_attempts: identifier (mobile), count, last

## Implemented (2026-10-09)
- All of the above; iteration_1 test: backend 32/32, frontend flows 100%

## Phase 2 request (2026-10-09)
Seller onboarding (shop profile with category, optional GSTIN, shop photo, opening hours, serviceable pincodes → pending_approval "Under review"), product catalog (name, description, category, price > 0, MRP ≥ price, unit, stock ≥ 0, up to 3 photos, is_active; search, edit, soft delete, quick stock, toggle, Out of stock badge; visible to buyers only when seller approved AND product active), temporary admin Approvals page (approve / reject with reason; rejected seller edits & resubmits).

## Implemented Phase 2 (2026-10-09)
- New collections: seller_profiles (user_id unique, shop_name, owner_name, shop_address, shop_pincode, category, gstin, shop_photo, opening_time, closing_time, serviceable_pincodes[], rejection_reason, submitted_at, reviewed_at); products (seller_id, name, description, category, price, mrp, unit, stock, photos[], is_active, is_deleted, created_at, updated_at); files (storage_path, owner_id, content_type, original_filename, size, is_deleted, created_at)
- Emergent object storage for images (backend/storage.py), served via public GET /api/files/{id}
- Routes in backend/seller_routes.py; buyer "Sellers near you" lists approved sellers serving the buyer's pincode
- iteration_2: backend 41/41 + 32/32 regression, frontend flows 100%

## Phase 3 request (2026-10-10)
Buyer browsing, cart and checkout with MOCK payment (gateway-swappable): pincode on first visit (manual + "Use my location"), waitlist for unserved pincodes; discovery of approved non-suspended sellers by exact pincode; seller cards (Open/Closed, rating placeholder); seller page with search + category filter; global search; single-seller cart with clear-cart dialog, stock limits, item total + delivery fee + grand total; saved addresses with seller-serves-pincode check; mock payment success/failure + retry; orders with LK-000123 IDs, 4-digit delivery OTP, price snapshot; My Orders page. Acceptance: 560001 visibility, clear-cart dialog, stock cap, correct totals.

## Implemented Phase 3 (2026-10-10)
- backend/buyer_routes.py (discovery, search, cart, addresses, checkout, payments, orders, waitlist, geo via OpenStreetMap Nominatim), backend/payments.py (MockGateway; finalize_payment is gateway-agnostic)
- New collections: carts, addresses, payments (snapshot + address + provider + status), orders, counters, waitlist
- 560001 (MG Road / Bengaluru GPO) seeded as active test pincode
- iteration_3: 28/28 backend; full UI flow (cart → dialog → address → fail → retry → success → My Orders) verified manually at 390px

## Phase 4 request (2026-10-22)
Order lifecycle: backend state machine (placed → accepted | rejected_by_seller | cancelled_by_buyer; accepted → ready_for_pickup | cancelled_by_seller; ready_for_pickup → picked_up; picked_up → out_for_delivery → delivered) with history log; stock restore on rejection/cancellation; seller Orders tab (New/Accepted/Ready/Completed/Cancelled, masked phone until accepted, Accept/Reject/Ready/Cancel with reasons); auto-cancel after 15 min (configurable); buyer tracking page with step tracker, OTP only at out_for_delivery, cancel only while placed, 15s polling; refund_due on cancel/reject.

## Implemented Phase 4 (2026-10-22)
- backend/orders_routes.py: TRANSITIONS map + apply_transition (atomic, history, stock restore, refund_due), POST /api/orders/{id}/status, GET /api/seller/orders, GET /api/buyer/orders(/{id}), PATCH /api/admin/settings (order_accept_timeout_minutes), POST /api/cron/expire-orders (Bearer WEBHOOK_CRON_SECRET, idempotent via cron_runs)
- Auto-cancel = lazy expiry on every order read/change + platform cron every 15 min (.emergent/crons.yml); status cancelled_auto (actor system)
- Seller can also cancel from ready_for_pickup (before pickup)
- iteration_4: 14/14 phase4 + 101/101 regression; frontend flows pass; ReasonDialog state fixes applied after

## Backlog
- P0: Seller order inbox (accept/reject), delivery partner job assignment + OTP verification, real payment gateway
- P1: Admin Users UI (suspend), admin Settings editing, delivery partner approvals, ratings
- P2: Hindi/Bengali translations, analytics, disputes

## Next tasks
- Approvals workbench UI on top of PATCH /api/admin/users/{id}/status
