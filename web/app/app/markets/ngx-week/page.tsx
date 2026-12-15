"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

// The week in review is one page with an exchange switch; this keeps the older link working.
export default function Redirect() {
  const router = useRouter();
  useEffect(() => { router.replace("/markets/week?market=ngx"); }, [router]);
  return null;
}
