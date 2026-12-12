#!/usr/bin/env bash
# Health check for payments: asks each public checkout endpoint for a Stripe Checkout link (nothing is charged;
# unpaid sessions expire) and checks the signed-in ones answer "Please sign in first." rather than crashing.
U=https://wpkfxynevyaxmiikzgsb.supabase.co/functions/v1
K=sb_publishable_XhPkpSKRuwGc-Jg2Ka2Jdw_3cqB9-Vk
call() { curl -s -m 30 -X POST "$U/$1" -H "Content-Type: application/json" -H "apikey: $K" -H "Authorization: Bearer $K" -d "$2" | head -c 160 | sed -E 's#(https://checkout.stripe.com/c/pay/[a-zA-Z0-9_]{12})[^"]*#\1…#'; echo; }
echo "report:    $(call create-report-checkout '{"postcode":"CR0 1LF","radius":800}')"
echo "appraisal: $(call create-report-checkout '{"postcode":"CR0 1LF","radius":800,"kind":"appraisal"}')"
echo "timeline:  $(call create-report-checkout '{"postcode":"CR0 1LF","kind":"timeline","borough":"Croydon","homes":120,"stage":"approved"}')"
echo "plan:      $(call create-checkout '{"plan":"pro","interval":"month"}')"
echo "portal:    $(call customer-portal '{}')"
echo "verify:    $(call verify-report '{"session_id":"cs_test_none"}')"
echo "tl-report: $(call timeline-report '{"postcode":"CR0 1LF","borough":"Croydon","homes":120}')"
