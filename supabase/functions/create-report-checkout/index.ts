// POST { postcode, radius, kind? } -> { url } of a Stripe Checkout for one Postcode Report (£12, PRICE_REPORT)
// or one AI Planning Appraisal (kind "appraisal", PRICE_APPRAISAL), or one Timeline Report (kind "timeline", PRICE_TIMELINE,
// with borough, homes, stage, tall, loan, rate carried through to /timeline/report/). No account needed.
import { cors, json, stripe, SITE } from "../_shared/common.ts";

Deno.serve(async (req) => {
  try { return await handle(req); } catch (e) {
    // Stripe errors (e.g. a price ID from test mode, or a product ID instead of a price ID) come back as a clear message
    console.error("checkout failed", e);
    return json({ error: "Checkout couldn’t start: " + String((e as Error)?.message || e).slice(0, 200) }, 502);
  }
});

async function handle(req: Request): Promise<Response> {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const body = await req.json().catch(() => ({}));
  const { postcode, radius, kind } = body;
  const pc = String(postcode || "").toUpperCase().replace(/\s+/g, " ").trim();
  if (!/^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$/.test(pc)) return json({ error: "Please enter a full UK postcode." }, 400);
  const r = [400, 800, 1600].includes(Number(radius)) ? Number(radius) : 800;
  if (kind === "timeline") {
    const price = Deno.env.get("PRICE_TIMELINE");
    if (!price) return json({ error: "Timeline Reports aren't on sale yet." }, 503);
    const p = new URLSearchParams({ pc, b: String(body.borough || "").slice(0, 40), h: String(Math.max(10, Math.min(20000, Number(body.homes) || 10))),
      st: ["pre", "approved", "building"].includes(body.stage) ? body.stage : "approved", tall: body.tall ? "1" : "0",
      loan: String(Math.max(0, Number(body.loan) || 0)), rate: String(Math.max(0, Math.min(50, Number(body.rate) || 0))) });
    const s = await stripe.checkout.sessions.create({
      mode: "payment", line_items: [{ price, quantity: 1 }], allow_promotion_codes: true,
      metadata: { postcode: pc, kind: "timeline", borough: p.get("b") ?? "", homes: p.get("h") ?? "" },
      success_url: `${SITE}/timeline/report/?${p.toString()}&session={CHECKOUT_SESSION_ID}`,
      cancel_url: `${SITE}/timeline/?${p.toString()}`,
    });
    return json({ url: s.url });
  }
  const k = kind === "appraisal" ? "appraisal" : "report";
  const price = Deno.env.get(k === "appraisal" ? "PRICE_APPRAISAL" : "PRICE_REPORT");
  if (!price) return json({ error: k === "appraisal" ? "Planning Appraisals aren't on sale yet." : "Reports aren't on sale yet." }, 503);
  const q = `pc=${encodeURIComponent(pc)}&r=${r}${k === "appraisal" ? "&type=appraisal" : ""}`;
  const s = await stripe.checkout.sessions.create({
    mode: "payment",
    line_items: [{ price, quantity: 1 }],
    metadata: { postcode: pc, radius: String(r), kind: k },
    allow_promotion_codes: true,
    success_url: `${SITE}/report.html?${q}&session={CHECKOUT_SESSION_ID}`,
    cancel_url: `${SITE}/report.html?${q}`,
  });
  return json({ url: s.url });
}
