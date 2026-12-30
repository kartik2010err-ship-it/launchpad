/** Science fair categories, in the order the forms show them. */
export const CATEGORIES: [string, string][] = [
  ["computer_science", "Computer science"],
  ["biomedical_science", "Biomedical science"],
  ["environmental_science", "Environmental science"],
  ["physics", "Physics"],
  ["chemistry", "Chemistry"],
  ["engineering", "Engineering"],
  ["behavioral_social_science", "Behavioural / social science"],
  ["mathematics", "Mathematics"],
  ["other", "Other"],
];

export function categoryLabel(value: string): string {
  return CATEGORIES.find(([key]) => key === value)?.[1] ?? value;
}
