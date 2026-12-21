import { NIGERIA_ROWS, type NigeriaRow } from "./nigeria-evidence-data";

const INCLUDED_DEAL_ID = "a14962508fcbd214";
const EXCLUDED_STUDENT_LOAN_ID = "a55be94547675be5";

function getSnapshotRecord(id: string): NigeriaRow {
  const row = NIGERIA_ROWS.find((record) => record.id === id);
  if (!row) {
    throw new Error(`Education report source record ${id} is missing from the Nigeria evidence snapshot`);
  }
  return row;
}

/**
 * Education-related records reviewed from the frozen Nigeria deal-database snapshot.
 * The Codar round is included; the NELFUND student-loan disbursement is retained as
 * an adjacent record but excluded from company financing totals.
 */
export const EDUCATION_DEAL_RECORD = getSnapshotRecord(INCLUDED_DEAL_ID);
export const EDUCATION_ADJACENT_RECORD = getSnapshotRecord(EXCLUDED_STUDENT_LOAN_ID);

export const EDUCATION_DATABASE_SNAPSHOT = {
  frozenAt: "18 December 2026",
  coverageStart: "18 December 2025",
  coverageEnd: "17 December 2026",
  sourceFile: "web/lib/nigeria-evidence-data.ts",
} as const;
