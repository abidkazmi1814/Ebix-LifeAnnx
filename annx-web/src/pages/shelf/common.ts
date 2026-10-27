// Code lists shared by the shelf and restriction screens (they mirror backend annx/shelf/restrictions.py).

export const US_STATES = [
  "AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DC", "DE", "FL", "GA", "HI", "IA", "ID", "IL", "IN", "KS", "KY", "LA",
  "MA", "MD", "ME", "MI", "MN", "MO", "MS", "MT", "NC", "ND", "NE", "NH", "NJ", "NM", "NV", "NY", "OH", "OK", "OR",
  "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VA", "VT", "WA", "WI", "WV", "WY",
];

export const TRANSACTION_TYPES = ["new_business", "subsequent_premium"];

/** "subsequent_premium" → "subsequent premium". */
export const label = (code: string) => code.replace(/_/g, " ");

/** One-line description of a restriction's values, e.g. "owner age ≤ 75". */
export function describeValues(type: string, values: Record<string, unknown>): string {
  const list = (key: string) => ((values[key] as string[] | undefined) ?? []).map(label).join(", ");
  switch (type) {
    case "availability": {
      const states = (values.states as string[]) ?? [];
      const where = states.length >= US_STATES.length ? "all states" : states.join(", ");
      return `blocks ${list("transaction_types")} in ${where}`;
    }
    case "owner_type":
    case "plan":
    case "payment":
      return `allowed: ${list("allowed") || "none"}`;
    case "ages": {
      const { party, min, max } = values as { party: string; min?: number; max?: number };
      if (min !== undefined && max !== undefined) return `${party} age ${min}–${max}`;
      return min !== undefined ? `${party} age ≥ ${min}` : `${party} age ≤ ${max}`;
    }
    case "riders":
    case "programs":
      return `excluded: ${list("excluded")}`;
    case "e_signature":
      return values.allowed ? "e-signature allowed" : "e-signature not allowed";
    default:
      return JSON.stringify(values);
  }
}
