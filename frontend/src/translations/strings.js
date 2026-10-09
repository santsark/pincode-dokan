// Single source for all UI text. Add new languages as sibling objects (e.g. hi, bn).
const en = {
  app: { name: "Parar Dokan", tagline: "Your neighbourhood shops, delivered", loading: "Loading..." },
  roles: { buyer: "Buyer", seller: "Seller", delivery_partner: "Delivery Partner", admin: "Admin" },
  roleHints: {
    buyer: "Shop from local sellers near you",
    seller: "List your shop's products",
    delivery_partner: "Pick up & deliver orders",
  },
  statuses: {
    active: "Active", pending_approval: "Pending approval", approved: "Approved",
    rejected: "Rejected", suspended: "Suspended",
  },
  banners: {
    pending_approval: { title: "Your account is under review", body: "Our team will verify your details shortly. You'll get full access once approved." },
    approved: { title: "Your account is approved", body: "You're all set. New features will appear here soon." },
    rejected: { title: "Your application was not approved", body: "Please contact Parar Dokan support for more details." },
    suspended: { title: "Your account is suspended", body: "Access is paused. Please contact Parar Dokan support." },
  },
  auth: {
    login: "Log in", signup: "Sign up", welcome: "Welcome back", create: "Create your account",
    name: "Full name", namePh: "e.g. Rina Das", mobile: "Mobile number", mobilePh: "10-digit mobile",
    password: "Password", passwordPh: "At least 6 characters", email: "Email (optional)", emailPh: "you@example.com",
    role: "I want to join as", pincodes: "Pincodes you serve (optional)",
    pincodesHint: "You can add or change these later.",
    submitLogin: "Log in", submitSignup: "Create account", working: "Please wait...",
    errMobile: "Enter a valid 10-digit Indian mobile number (starts with 6-9)",
    errPassword: "Password must be at least 6 characters", errName: "Please enter your name",
    errEmail: "Please enter a valid email or leave it empty",
    noAccount: "New to Parar Dokan?", haveAccount: "Already have an account?",
  },
  header: { logout: "Log out", menu: "Menu" },
  buyer: {
    deliverTo: "Delivering to", choose: "Choose your pincode", inputPh: "Enter 6-digit pincode",
    check: "Set", serviceable: "Serviceable areas", saved: "Pincode updated",
    errFormat: "Pincode must be exactly 6 digits", deliveryFee: "Delivery fee in your area",
    sellersTitle: "Sellers near you", sellersEmpty: "No sellers near you yet",
    sellersEmptyBody: "Local shops in your pincode will appear here soon.",
    pickFirst: "Pick your pincode to see sellers who deliver to you.",
  },
  seller: {
    title: "Seller dashboard", products: "Products", orders: "Orders",
    productsEmpty: "No products yet", productsBody: "Product listing is coming in the next phase.",
    ordersEmpty: "No orders yet", ordersBody: "Incoming orders will appear here.",
    servedPincodes: "Pincodes you serve", none: "None added yet",
  },
  delivery: {
    title: "Delivery partner dashboard", jobs: "Jobs", earnings: "Earnings",
    jobsEmpty: "No delivery jobs right now", jobsBody: "Pickup and delivery jobs will appear here.",
    totalEarnings: "Total earnings", payoutsEmpty: "No payouts yet", payoutsBody: "Your payout history will appear here.",
    zones: "Your delivery pincodes", none: "None added yet",
  },
  admin: {
    console: "Admin console",
    nav: { approvals: "Approvals", orders: "Orders", disputes: "Disputes", users: "Users", settings: "Settings", analytics: "Analytics" },
    placeholderTitle: "Coming soon", placeholderBody: "This section will be built in a later phase.",
  },
  errors: { generic: "Something went wrong. Please try again.", forbidden: "You don't have access to this page." },
};

export const translations = { en };
export const t = translations.en;
