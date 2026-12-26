"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Container } from "../../../../components/primitives";
import { ErrorNote, Loading, PageHeader } from "../../../../components/app/ui";
import { ProgrammeList } from "../../../../components/ProgrammeList";
import { ShareButtons } from "../../../../components/ShareButtons";
import { ApiError } from "../../../../lib/api";
import { get } from "../../../../lib/market";
import type { ProgrammesResponse } from "../../../../lib/programmes";
import { SITE } from "../../../../lib/site";

const TITLE = "Grants, accelerators and prizes for African founders";

export default function FounderProgrammesPage() {
  const [data, setData] = useState<ProgrammesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    get<ProgrammesResponse>("/api/founder-programmes")
      .then(setData)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Programmes could not be loaded."));
  }, []);

  return (
    <Container className="max-w-5xl py-10 lg:py-14">
      <Link href="/investors" className="text-[0.8125rem] text-[color:var(--muted)] hover:text-[color:var(--text)]">
        ← Investor screener
      </Link>
      <div className="mt-4">
        <PageHeader eyebrow="Funding beyond equity rounds" title={TITLE}>
          Each entry is described from the programme&apos;s own pages. Deadlines and whether a call is open are not recorded because they change, so check the programme&apos;s page before you apply.
        </PageHeader>
        <div className="-mt-4 mb-6">
          <p className="mb-2 text-xs text-[color:var(--muted)]">
            This list is also public, so you can share it with anyone: <Link href="/grants" className="text-verified hover:underline">the public page</Link>.
          </p>
          <ShareButtons title={TITLE} text="Grants, accelerators and prizes for African founders, each read from the programme's own page." url={`${(SITE.url ?? "https://deal-intelligence.app").replace(/\/$/, "")}/grants`} />
        </div>
      </div>
      {error && <ErrorNote message={error} />}
      {!data && !error && <Loading label="Loading programmes…" />}
      {data && (
        <>
          <p className="mb-4 text-xs leading-relaxed text-[color:var(--muted)]">{data.note} Entries marked as read or updated automatically were taken from the official page by the weekly job and were not reviewed by a person. Looking for investors instead?{" "}
            <Link href="/investors/fit" className="text-verified hover:underline">Find investor fit</Link>.</p>
          <ProgrammeList programmes={data.programmes} />
        </>
      )}
    </Container>
  );
}
