// Public config for terrayne.co accounts. The anon key is designed to be public (data is protected by row-level security).
window.TERRAYNE = {
  supabaseUrl: "https://wpkfxynevyaxmiikzgsb.supabase.co",
  turnstileSiteKey: "0x4AAAAAAGF0aHOUGMay74-L",
  supabaseAnonKey: "sb_publishable_XhPkpSKRuwGc-Jg2Ka2Jdw_3cqB9-Vk",
  prices: { pro: { month: 29, year: 290 }, enterprise: { month: 99, year: 990 }, appraisal: 99, timeline: 249 }  // "enterprise" is sold as "Team"; appraisal = one AI Planning Appraisal (match the PRICE_APPRAISAL Stripe price)
};
