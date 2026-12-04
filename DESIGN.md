---
name: ARIADNE · WaselCare
description: One patient record, a calm workspace for each person who cares for it.
colors:
  warm-paper: "#F5F2EC"
  surface-white: "#FFFFFF"
  ink-stone: "#1C1917"
  body-stone: "#57534E"
  muted-stone: "#78716C"
  hairline-stone: "#E7E5E4"
  care-teal: "#0D655E"
  care-teal-deep: "#0B4F4A"
  care-teal-mist: "#EEF7F6"
  confirmed-sky: "#0EA5E9"
  review-amber: "#F59E0B"
  refusal-rose: "#E11D48"
  success-emerald: "#047857"
  receipt-violet: "#5B21B6"
typography:
  display:
    fontFamily: "Newsreader, ui-serif, Georgia, serif"
    fontSize: "2.5rem"
    fontWeight: 500
    lineHeight: 1.1
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Newsreader, ui-serif, Georgia, serif"
    fontSize: "1.25rem"
    fontWeight: 500
    lineHeight: 1.25
  title:
    fontFamily: "Instrument Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 500
    lineHeight: 1.4
  body:
    fontFamily: "Instrument Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Instrument Sans, ui-sans-serif, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.14em"
  mono:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "11px"
    fontWeight: 500
rounded:
  seal: "4px"
  control: "6px"
  button: "8px"
  surface: "12px"
  pill: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.care-teal}"
    textColor: "{colors.surface-white}"
    rounded: "{rounded.button}"
    padding: "8px 16px"
  button-primary-hover:
    backgroundColor: "{colors.care-teal-deep}"
  button-secondary:
    backgroundColor: "{colors.surface-white}"
    textColor: "{colors.ink-stone}"
    rounded: "{rounded.button}"
    padding: "8px 16px"
  card:
    backgroundColor: "{colors.surface-white}"
    rounded: "{rounded.surface}"
    padding: "20px"
  badge-status:
    rounded: "{rounded.pill}"
    padding: "2px 10px"
  trust-seal:
    textColor: "{colors.receipt-violet}"
    typography: "{typography.mono}"
    rounded: "{rounded.seal}"
    padding: "2px 8px"
---

# Design System: ARIADNE · WaselCare

## Overview

**Creative North Star: "The Quiet Clinic Ledger"**

A care record you can trust at a glance, on warm paper rather than hospital white. The interface is calm and
spacious; it lets the content speak and saves colour for meaning. A serif display face gives pages a human,
written voice; a clear sans carries every control and value. Nothing decorates. Every colour beyond stone and teal
says something precise: who confirmed this, whether a person still has to look, whether something was refused.

It is an Operate surface for five kinds of people under different pressures: a patient reading on a phone, a doctor
with five minutes, a pharmacist with a queue. Density rises for professionals (tables, compact cards) and falls for
patients (one idea per block, bigger type, more air), but the materials stay the same.

**Key Characteristics:**
- Warm paper canvas (`#F5F2EC`), white surfaces with hairline borders and an almost invisible shadow.
- One accent, teal, for action and for clinician-verified records.
- Status colours are semantic only and always come with words.
- Serif for page and section titles; sans for everything you act on.
- Honest labels ("Synthetic demo data", "AI Draft — Requires Review", "simulated") are part of the visual system.

## Colors

A warm neutral world with one teal voice and a small, strict set of semantic hues.

### Primary
- **Care Teal** (#0D655E, Tailwind `brand-600`): primary buttons, links, active navigation, the clinician-verified
  marker. Hover deepens to **Care Teal Deep** (#0B4F4A). **Care Teal Mist** (#EEF7F6) tints active chips.

### Semantic
- **Confirmed Sky** (`sky-*`): patient-confirmed facts and informational notes.
- **Review Amber** (`amber-*`): AI-extracted, needs review, synthetic data. Paired with a dashed border on surfaces.
- **Refusal Rose** (`rose-*`): refusals, rejected items, destructive confirmation, severe allergy warnings.
- **Success Emerald** (`emerald-*`): completed actions and passed checks.
- **Receipt Violet** (`violet-*`): the trust-layer seal and receipt only. Never a verification status.

### Neutral
- **Warm Paper** (#F5F2EC): page canvas and focus-ring offset.
- **Surface White** (#FFFFFF): cards, panels, dialogs.
- **Ink Stone** (#1C1917, `stone-900`): headings and primary text.
- **Body Stone** (#57534E, `stone-600`): descriptions and secondary text.
- **Muted Stone** (#78716C, `stone-500`): metadata, timestamps. Not lighter than this for text.
- **Hairline Stone** (#E7E5E4, `stone-200`): borders and dividers, often at 80 % opacity.

### Named Rules
**The Status Speaks Rule.** A semantic hue appears only when it carries a status, and always next to the words of
that status. Never as decoration.

**The Five Provenances Rule.** Self-reported, AI-extracted, patient-confirmed, clinician-verified and rejected each
keep their own colour and surface (`PROVENANCE_STYLE`). Nothing else may borrow their treatment.

**The Violet Receipt Rule.** Violet belongs to the cryptographic receipt alone, so a seal can never be read as
"verified".

## Typography

**Display Font:** Newsreader (with Georgia, serif)
**Body Font:** Instrument Sans (with system-ui, sans-serif)
**Label/Mono Font:** system monospace, for hashes, IDs and the trust seal

**Character:** a literary serif that sounds like a person wrote the page, over a neutral, legible sans.

### Hierarchy
- **Display** (500, 2rem to 2.5rem, 1.1): page titles in the patient workspace.
- **Headline** (500, 1.125rem to 1.25rem, 1.25): card and section titles.
- **Title** (500, 15px, 1.4): item names inside cards.
- **Body** (400, 14px to 15px, 1.5): text and values. Patient-facing explanations use 15px.
- **Label** (600, 11px, 0.14em, uppercase): eyebrows above titles. Never for sentences.
- **Mono** (500, 11px to 12.5px): hashes, transaction IDs, the seal.

### Named Rules
**The Readable Floor Rule.** Sentences are at least 14px (`text-sm`); 12px (`text-xs`) is for metadata only.

## Layout

Centred column, `max-w-6xl`, with 16px gutters on phones and 24px from `sm`. Pages stack sections with 24px to 32px
between them. Workspaces use a 12-column grid from `lg` (7/5 for main and aside on the patient side, 2/1 on the
pharmacy side) and collapse to one column below. Controls wrap rather than overflow; tables scroll inside their card.

## Elevation & Depth

Almost flat. Depth comes from white surfaces on warm paper and hairline borders. One shadow exists for surfaces
(`0 1px 2px rgba(41,37,36,0.04)`) and one for the receipt drawer (`shadow-xl`) because it floats over the page.
The sticky header uses the canvas colour at 90 % with a backdrop blur.

## Shapes

Soft but not bubbly. Surfaces 12px (`rounded-xl`), buttons and alerts 8px (`rounded-lg`), inputs 6px
(`rounded-md`). Status badges are full pills. The trust seal alone is near-square (4px), so its silhouette differs
from every status badge.

## Components

### Buttons
- **Shape:** gently rounded (8px).
- **Primary:** Care Teal on white text, 8px × 16px (`sm`: 6px × 12px).
- **Hover / Focus:** deepens to Care Teal Deep; focus shows a 2px teal ring offset on warm paper.
- **Secondary:** white with a stone border. **Ghost:** text only. **Danger:** rose, for destructive confirmation only.

### Status badges
- Pills with a tinted background, a 1px border and medium 12px text. Tones: neutral, info (sky), success
  (emerald), warning (amber), danger (rose). `ProvenanceBadge` and `AIStatusBadge` map statuses to these tones.

### Cards / Panels
- **Corner Style:** 12px. **Background:** white. **Border:** hairline stone at 80 %. **Padding:** 20px (24px from
  `sm` on patient panels).

### Inputs / Fields
- **Style:** white, stone-300 border, 6px to 8px radius, 14px text, visible label above.
- **Focus:** teal border and the shared focus ring. **Error:** a rose alert with the reason, in words.

### Alerts
- Tinted box, 8px radius, optional bold title. `role="alert"`. Tones mirror the badges.

### Trust seal (signature component)
- Square-cornered monospace chip with a shield icon, violet ink on violet-50: "Signed · Hedera (simulated)".
  "Not signed" uses a dashed stone border. Opens the receipt drawer. Always says "simulated".

## Do's and Don'ts

### Do:
- **Do** keep the canvas warm paper (#F5F2EC) and surfaces white with hairline borders.
- **Do** pair every status colour with its words, and keep the provenance treatments distinct.
- **Do** keep honest labels visible: "Synthetic demo data", "AI Draft — Requires Review", "Status unknown",
  "simulated".
- **Do** give every interactive element a visible focus ring and a 44px touch target on patient screens where possible.

### Don't:
- **Don't** use a semantic hue as decoration or a gradient.
- **Don't** make a trust seal, a verification badge and an AI status badge look alike.
- **Don't** soften refusal, unknown/pending or AI-draft wording to make a screen feel friendlier.
- **Don't** put sentences below 14px or text lighter than stone-500 on white.
- **Don't** add a UI library; stay on Tailwind and lucide-react.
