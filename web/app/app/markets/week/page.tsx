"use client";

import { useEffect, useState } from "react";
import { MarketWeek } from "../../../../components/app/MarketWeek";
import { WEEK_MARKET_LIST, isWeekMarket, type WeekMarket } from "../../../../lib/weekMarkets";
import { Container } from "../../../../components/primitives";

export default function WeekPage() {
  const [market, setMarket] = useState<WeekMarket>("ngx");

  useEffect(() => {
    const m = new URLSearchParams(window.location.search).get("market");
    if (isWeekMarket(m)) setMarket(m);
  }, []);

  function choose(m: WeekMarket) {
    setMarket(m);
    window.history.replaceState(null, "", `/markets/week?market=${m}`);
  }

  return (
    <>
      <Container className="max-w-5xl pt-10">
        <div role="group" aria-label="Exchange" className="flex flex-wrap gap-2">
          {WEEK_MARKET_LIST.map((m) => (
            <button key={m.key} type="button" aria-pressed={market === m.key} onClick={() => choose(m.key)}
              className={`btn ${market === m.key ? "btn-primary" : "btn-ghost"} text-sm`}>{m.label}</button>
          ))}
        </div>
      </Container>
      <MarketWeek key={market} market={market} />
    </>
  );
}
