import type {
  ConsultationOut,
  DocumentOut,
  PrepItem,
  PrepSymptomIn,
  PreparationContent,
  PreparationInputs,
} from '@/types/api';

/** Sections of PreparationContent that hold a list of items (`reason` is a single item). */
export const LIST_SECTIONS = [
  'symptoms',
  'history',
  'questions',
  'to_communicate',
  'gaps',
] as const;
export type ListSection = (typeof LIST_SECTIONS)[number];
export type ReviewSection = 'reason' | ListSection;
export const REVIEW_SECTIONS: readonly ReviewSection[] = ['reason', ...LIST_SECTIONS];

/** Server limits (backend/app/schemas/preparations.py). */
export const MAX_ITEMS_PER_SECTION = 30;
export const MAX_ITEM_LENGTH = 1000;
export const MAX_SUMMARY_LENGTH = 2000;

export function sectionItems(content: PreparationContent, section: ReviewSection): PrepItem[] {
  if (section === 'reason') return content.reason ? [content.reason] : [];
  return content[section];
}

export function allItems(content: PreparationContent | null): PrepItem[] {
  if (!content) return [];
  return REVIEW_SECTIONS.flatMap((section) => sectionItems(content, section));
}

/** Returns a copy of `content` with the items of `section` replaced. */
export function withSectionItems(
  content: PreparationContent,
  section: ReviewSection,
  items: PrepItem[],
): PreparationContent {
  if (section === 'reason') return { ...content, reason: items[0] ?? null };
  return { ...content, [section]: items };
}

/**
 * Id (≤ 16 characters) for an item the patient adds. It must not collide with an id of the
 * saved content or of the AI draft: the server treats unknown ids as patient items
 * (origin "patient", no refs) and keeps the provenance of known ids.
 */
export function newItemId(...contents: (PreparationContent | null)[]): string {
  const used = new Set(contents.flatMap((content) => allItems(content).map((item) => item.id)));
  let index = used.size + 1;
  while (used.has(`u${index}`)) index += 1;
  return `u${index}`;
}

export function patientItem(id: string, text: string): PrepItem {
  return { id, text, origin: 'patient', refs: [], quote: null, edited: false };
}

export interface ManualContentLabels {
  symptom: (symptom: PrepSymptomIn) => string;
  document: (document: DocumentOut) => string;
  consultation: (consultation: ConsultationOut) => string;
}

/**
 * Non-AI organisation: the patient's own inputs, unchanged, every item marked "patient".
 * Used when the AI is unavailable or when the patient prefers not to use it.
 */
export function contentFromInputs(
  inputs: PreparationInputs,
  documents: readonly DocumentOut[],
  consultations: readonly ConsultationOut[],
  labels: ManualContentLabels,
  /** Ids already used by the saved content or the AI draft (never reused). */
  reserved: ReadonlySet<string> = new Set(),
): PreparationContent {
  let counter = 0;
  const item = (text: string) => {
    do counter += 1;
    while (reserved.has(`m${counter}`));
    return patientItem(`m${counter}`, text.slice(0, MAX_ITEM_LENGTH));
  };
  const chosenDocuments = documents.filter((document) => inputs.document_ids.includes(document.id));
  const chosenConsultations = consultations.filter((consultation) =>
    inputs.consultation_ids.includes(consultation.id),
  );
  return {
    summary: '',
    reason: inputs.reason ? item(inputs.reason) : null,
    symptoms: inputs.symptoms.map((symptom) => item(labels.symptom(symptom))),
    history: [
      ...chosenConsultations.map((consultation) => item(labels.consultation(consultation))),
      ...chosenDocuments.map((document) => item(labels.document(document))),
    ],
    questions: inputs.questions.map((question) => item(question)),
    to_communicate: inputs.info_to_share.map((info) => item(info)),
    gaps: [],
  };
}

export function hasAnyInput(inputs: PreparationInputs): boolean {
  return Boolean(
    inputs.reason ||
    inputs.symptoms.length ||
    inputs.questions.length ||
    inputs.info_to_share.length ||
    inputs.document_ids.length ||
    inputs.consultation_ids.length,
  );
}
