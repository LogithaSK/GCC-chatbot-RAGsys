// Heuristic helper for client-side UX awareness only.
// Backend IntentRouter + auth dependencies remain the single source of truth
// for distinguishing FAQs from personal complaint retrieval.
const EXPLICIT_TICKET_NUMBER = /\bGCC-\d{4}-\d{6}\b/i;
const PERSONAL_COMPLAINT_LOOKUP =
  /\b(?:check|track|show|get|view|what\s+happened\s+to)\s+(?:the\s+)?(?:status\s+of\s+)?my\s+(?:recent\s+|latest\s+|last\s+)?(?:complaint|grievance)\b|\bmy\s+(?:recent|latest|last)\s+(?:complaint|grievance)\b/i;

export function isComplaintSpecificQuery(text) {
  return EXPLICIT_TICKET_NUMBER.test(text) || PERSONAL_COMPLAINT_LOOKUP.test(text);
}
