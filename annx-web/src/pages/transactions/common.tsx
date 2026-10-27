import { Badge } from "@lifeannx/components/ui";
import type { TxSummary } from "../../api/types";

const STATUS_TONE: Record<string, string> = {
  pending: "info",
  submitted: "info",
  under_review: "warning",
  transmitted: "success",
  closed: "neutral",
  deleted: "neutral",
};

export const STATUSES = ["pending", "submitted", "under_review", "transmitted", "closed", "deleted"];

export function TxStatusBadge({ status }: { status: string }) {
  return (
    <Badge tone={STATUS_TONE[status] ?? "neutral"} testId="tx-status">
      {status.replace(/_/g, " ")}
    </Badge>
  );
}

export const money = (n: number | null | undefined) =>
  n === null || n === undefined ? "—" : `$${n.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;

export interface Column {
  id: string;
  label: string;
  sort?: string; // API sort key
  value: (t: TxSummary) => string;
}

/** Status of Business columns. "owner" and "status" are always shown; the rest can be switched off (LA-SOB-03). */
export const COLUMNS: Column[] = [
  { id: "owner", label: "Owner", sort: "owner", value: (t) => t.owner_name || "(no owner yet)" },
  { id: "product", label: "Product", sort: "product", value: (t) => `${t.carrier_product_code} · ${t.product_name}` },
  { id: "state", label: "State", sort: "state", value: (t) => t.state },
  { id: "premium", label: "Premium", sort: "premium", value: (t) => money(t.premium) },
  { id: "status", label: "Status", sort: "status", value: (t) => t.status },
  { id: "rep", label: "Rep", value: (t) => t.rep_name },
  { id: "unit", label: "Business unit", value: (t) => t.business_unit_name },
  { id: "confirmation", label: "Confirmation", value: (t) => t.confirmation_number ?? "—" },
  { id: "created", label: "Created", sort: "created", value: (t) => new Date(t.created_at).toLocaleDateString() },
  { id: "updated", label: "Last change", sort: "updated", value: (t) => new Date(t.updated_at).toLocaleString() },
];
export const FIXED_COLUMNS = ["owner", "status"];
export const DEFAULT_COLUMNS = ["owner", "product", "state", "premium", "status", "rep", "updated"];

/** Keep known columns in the canonical order, always including the fixed ones. */
export function normaliseColumns(ids: string[] | null | undefined): string[] {
  const wanted = new Set([...(ids && ids.length ? ids : DEFAULT_COLUMNS), ...FIXED_COLUMNS]);
  return COLUMNS.map((c) => c.id).filter((id) => wanted.has(id));
}

/** Clicking a column header: same column flips the order, a new column starts descending. */
export function nextSort(current: { sort: string; order: "asc" | "desc" }, column: string) {
  if (current.sort === column) return { sort: column, order: current.order === "asc" ? "desc" : "asc" } as const;
  return { sort: column, order: "desc" } as const;
}
