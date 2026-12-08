// POST { postcode, radius, kind? } -> { url } of a Stripe Checkout for one Postcode Report (£12, PRICE_REPORT)
// or one AI Planning Appraisal (kind "appraisal", PRICE_APPRAISAL). No account needed.
import { cors, json, stripe, SITE } from "../_shared/common.ts";

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  const { postcode, radius, kind } = await req.json().catch(() => ({}));
  const pc = String(postcode || "").toUpperCase().replace(/\s+/g, " ").trim();
  if (!/^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$/.test(pc)) return json({ error: "Please enter a full UK postcode." }, 400);
  const r = [400, 800, 1600].includes(Number(radius)) ? Number(radius) : 800;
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
});
