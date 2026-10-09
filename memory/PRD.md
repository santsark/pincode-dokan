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

## Backlog
- P0: Admin Approvals/Users UI (approve/reject/suspend — backend endpoints exist), admin Settings editing
- P1: Products, seller listing by pincode, cart/orders, delivery jobs
- P2: Hindi/Bengali translations, analytics, disputes

## Next tasks
- Approvals workbench UI on top of PATCH /api/admin/users/{id}/status
