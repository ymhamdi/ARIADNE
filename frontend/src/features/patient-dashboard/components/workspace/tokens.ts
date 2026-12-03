/**
 * Patient workspace design tokens (Member 3).
 *
 * Scoped to the patient/caregiver workspace so other members' screens are unaffected. Fonts are
 * provided as CSS variables by `app/(patient)/layout.tsx` (`--font-display`, `--font-sans`).
 * Colour roles:
 * - canvas: warm paper; surfaces: white with hairline borders; ink: stone.
 * - accent: the shared teal `brand` scale (Member 1's Tailwind config).
 * - amber is reserved for AI-extracted / awaiting review; rose for rejected / severe.
 */
import type { VerificationStatus } from "@/lib/types/contracts";

export const CANVAS = "bg-[#F5F2EC]";
export const DISPLAY = "font-[family-name:var(--font-display),ui-serif,Georgia,serif]";
export const EYEBROW = "text-[11px] font-semibold uppercase tracking-[0.14em] text-stone-500";
export const SURFACE =
  "rounded-xl border border-stone-200/80 bg-white shadow-[0_1px_2px_rgba(41,37,36,0.04)]";
export const FOCUS =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/60 focus-visible:ring-offset-2 focus-visible:ring-offset-[#F5F2EC]";
export const LINK = `font-medium text-brand-700 underline-offset-4 hover:underline ${FOCUS} rounded-sm`;

export interface ProvenanceStyle {
  /** Thin vertical marker beside a record line. */
  marker: string;
  /** Timeline node (circle) around the event icon. */
  node: string;
  /** Container treatment: AI extractions are dashed amber, never the same as verified records. */
  surface: string;
}

export const PROVENANCE_STYLE: Record<VerificationStatus, ProvenanceStyle> = {
  clinician_verified: {
    marker: "bg-brand-600",
    node: "border-brand-700 bg-brand-700 text-white",
    surface: "border-stone-200/80 bg-white",
  },
  patient_confirmed: {
    marker: "bg-sky-500",
    node: "border-sky-300 bg-white text-sky-700",
    surface: "border-stone-200/80 bg-white",
  },
  self_reported: {
    marker: "bg-stone-400",
    node: "border-stone-300 bg-white text-stone-600",
    surface: "border-stone-200/80 bg-white",
  },
  ai_extracted: {
    marker: "bg-amber-400",
    node: "border-dashed border-amber-400 bg-amber-50 text-amber-700",
    surface: "border-dashed border-amber-300 bg-amber-50/40",
  },
  rejected: {
    marker: "bg-rose-300",
    node: "border-rose-200 bg-white text-rose-500",
    surface: "border-stone-200/70 bg-stone-50/80",
  },
};
