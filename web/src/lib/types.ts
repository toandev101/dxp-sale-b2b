export type BrandTier = "A" | "B" | "C" | "S2" | "S1";
export type OrderingStatus = "none" | "facebook_only" | "static_web" | "has_ordering" | "unknown";
export type SalesStatus = "new" | "contacted" | "demo" | "proposal" | "won" | "lost";
export type ChainConfidence = "verified" | "high" | "medium" | "low" | "not_a_chain";

export interface SalesRepOption {
  id: number;
  email: string;
  full_name: string | null;
  role: "admin" | "sale";
}

export interface BrandRow {
  id: number;
  normalized_name: string;
  display_name: string;
  branch_count: number;
  avg_rating: number | null;
  total_votes: number;
  cuisines: string[];
  cities: string[];
  sample_photo_url: string | null;
  tier: BrandTier;
  lead_score: number;
  website: string | null;
  phone: string | null;
  ordering_status: OrderingStatus;
  tech_stack: string | null;
  chain_confidence: ChainConfidence;
  sales_status: SalesStatus;
  sales_notes: string | null;
  assigned_to_user_id: number | null;
  assigned_to_name: string | null;
  assigned_to_email: string | null;
  next_follow_up_at: string | null;
  on_grabfood: boolean;
  grabfood_url: string | null;
  grabfood_branches: number;
  on_shopeefood: boolean;
  shopeefood_url: string | null;
  shopeefood_branches: number;
  delivery_checked_at: string | null;
  email: string | null;
  hotline: string | null;
  facebook_url: string | null;
  instagram_url: string | null;
  tiktok_url: string | null;
  zalo_oa_url: string | null;
  company_name: string | null;
  tax_code: string | null;
  legal_representative: string | null;
  hq_address: string | null;
  data_sources: string[];
  updated_at: string;
}

export interface SalesRepKpi {
  userId: number;
  name: string;
  email: string;
  assigned: number;
  contacted: number;
  demo: number;
  proposal: number;
  won: number;
  dueToday: number;
}

export interface BranchRow {
  merchant_id: string;
  brand_id: number;
  source: string;
  full_name: string;
  chain_name: string | null;
  branch_name: string | null;
  address: string | null;
  city: string | null;
  city_id: number | null;
  latitude: number | null;
  longitude: number | null;
  rating: number | null;
  vote_count: number;
  cuisines: string[];
  phone: string | null;
  website: string | null;
  photo_url: string | null;
  grab_url: string | null;
}

export interface DashboardSummary {
  qualifyingBrands: number;
  totalBrands: number;
  qualifyingBranches: number;
  totalBranches: number;
  tierACount: number;
  avgLeadScore: number | null;
  avgRating: number | null;
  totalCities: number;
}

export interface MarketChartItem {
  label: string;
  brands: number;
  branches: number;
}

export interface MarketChartsData {
  byCity: MarketChartItem[];
  byTier: { tier: BrandTier; label: string; brands: number; branches: number }[];
  byCuisine: MarketChartItem[];
}

export interface BrandsApiResponse {
  brands: BrandRow[];
  summary: DashboardSummary;
  charts: MarketChartsData;
  salesKpi: SalesRepKpi[];
  filters: {
    cities: string[];
    cuisines: string[];
    salesReps: SalesRepOption[];
  };
}

export interface DemoRequestRow {
  id: number;
  request_id: string;
  full_name: string;
  phone: string | null;
  email: string;
  company: string;
  business_type: string | null;
  job_title: string | null;
  locations: string | null;
  notes: string | null;
  source: string | null;
  status: SalesStatus;
  created_at: string;
  updated_at: string;
}

export interface DemoRequestsSummary {
  total: number;
  newCount: number;
  contactedCount: number;
  demoCount: number;
  wonCount: number;
}

export interface DemoRequestsApiResponse {
  requests: DemoRequestRow[];
  summary: DemoRequestsSummary;
}
