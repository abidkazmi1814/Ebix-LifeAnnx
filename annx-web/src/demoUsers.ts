// Synthetic users seeded by `python -m annx db seed` (backend/annx/seed.py). Development keys only.
export interface DemoUser {
  key: string;
  name: string;
  persona: string;
  partner: string;
}

export const DEMO_USERS: DemoUser[] = [
  { key: "annx_dev_rep", name: "Alex Rivera", persona: "Sales rep", partner: "Summit Ridge Securities" },
  { key: "annx_dev_rep2", name: "Jordan Lee", persona: "Sales rep", partner: "Summit Ridge Securities" },
  { key: "annx_dev_reviewer", name: "Morgan Chen", persona: "Reviewer", partner: "Summit Ridge Securities" },
  { key: "annx_dev_firm_admin", name: "Sam Okafor", persona: "Firm administrator", partner: "Summit Ridge Securities" },
  {
    key: "annx_dev_product_admin",
    name: "Taylor Brooks",
    persona: "Distributor product administrator",
    partner: "Summit Ridge Securities",
  },
  { key: "annx_dev_compliance", name: "Casey Nguyen", persona: "Compliance administrator", partner: "Summit Ridge Securities" },
  { key: "annx_dev_ops", name: "Riley Adams", persona: "Operations analyst", partner: "Summit Ridge Securities" },
  { key: "annx_dev_auditor", name: "Drew Patel", persona: "Auditor", partner: "Summit Ridge Securities" },
  {
    key: "annx_dev_carrier_analyst",
    name: "Jamie Ortiz",
    persona: "Carrier product and implementation analyst",
    partner: "Example Annuity Company",
  },
  { key: "annx_dev_forms_admin", name: "Avery Kim", persona: "Carrier forms administrator", partner: "Example Annuity Company" },
  { key: "annx_dev_operator", name: "Quinn Harper", persona: "Platform operator", partner: "LifeAnnx Platform Operations" },
  { key: "annx_dev_harbor_rep", name: "Pat Morgan", persona: "Sales rep", partner: "Harborview Financial" },
  { key: "annx_dev_harbor_admin", name: "Jesse Lane", persona: "Firm administrator", partner: "Harborview Financial" },
];
