# Post-Hoc Evaluation: Optimized v2 (Frozen 15 Questions)

*(Post-hoc run after v1 failure analysis; scores pending manual review.)*

### V2-01 (Q01)
- **Question:** How do I make cold brew at home using ground coffee?
- **Expected:** Mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain (`kb-002`).
- **Route / Tokens:** `llm:light:top_k` (365 in / 37 out)
- **Answer:** For cold brew at home, mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-02 (Q02)
- **Question:** How do I order cold brew?
- **Expected:** Cover available cold brew products/packs (Classic and Hazelnut Cold Brew 200 ml bottles and 6-packs; Classic 6-pack ₹540) (`kb-006`, `kb-007`) and accepted payment options (UPI, cards, net banking, COD up to ₹3,000 with ₹30 fee) (`kb-015`) without inventing checkout steps/URLs or triggering the order-status handover (`kb-004`).
- **Route / Tokens:** `llm:light:top_k` (554 in / 177 out)
- **Answer:** Hello! Here are the available products and packs for our Ready-to-Drink Cold Brew: - **Classic Cold Brew 6-pack (200 ml x 6):** ₹540 (MRP ₹600) *(Note: We also offer Classic and Hazelnut in individual 200 ml bottles, though specific individual pricing is not listed in my knowledge base).*  **Shipping & Delivery:** - Standard shipping is **free** on orders of ₹499 or more.  - Orders below ₹499 have a ₹60 delivery fee.  **Accepted Payment Options:** - UPI, credit/debit cards, net banking, and Cash on Delivery (COD) for orders up to ₹3,000.  - Please note that COD orders carry a ₹30 cash handling fee.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-03 (Q03)
- **Question:** How long does Daily Brew cold brew last after opening, and at what temperature should I store it?
- **Expected:** Finish within 7 days after opening and keep refrigerated at 2–6°C (`kb-001`).
- **Route / Tokens:** `llm:light:top_k` (356 in / 27 out)
- **Answer:** Once opened, finish your Daily Brew cold brew within 7 days. You should keep it refrigerated at 2–6°C.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-04 (Q04)
- **Question:** How should I store my coffee beans after opening the pack?
- **Expected:** Store in an airtight container away from sunlight and use within 4 weeks of opening (`kb-001`).
- **Route / Tokens:** `llm:light:top_k` (369 in / 19 out)
- **Answer:** Store coffee beans in an airtight container away from sunlight; use within 4 weeks of opening.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-05 (Q05)
- **Question:** How much caffeine is in one 200 ml bottle of Daily Brew cold brew vs instant coffee?
- **Expected:** About 150 mg caffeine in a 200 ml cold brew bottle and about 60 mg in one cup of instant coffee (`kb-005`).
- **Route / Tokens:** `llm:light:top_k` (360 in / 36 out)
- **Answer:** One 200 ml bottle of Daily Brew cold brew has about 150 mg of caffeine, while one cup of our instant coffee has about 60 mg.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-06 (Q06)
- **Question:** Is there any discount code available and do you offer free shipping?
- **Expected:** Promo code `BREW15` gives flat 15% off on orders above ₹799; free shipping above ₹499 (₹60 fee below ₹499) (`kb-008`).
- **Route / Tokens:** `llm:light:top_k` (345 in / 59 out)
- **Answer:** Yes! You can use promo code **BREW15** for a flat 15% off on orders above ₹799.   Standard shipping is free on orders of ₹499 or more (orders below ₹499 have a ₹60 delivery fee).
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-07 (Q07)
- **Question:** My order hasn't arrived yet. Where is my order?
- **Expected:** Ask for the customer's order number and hand over / offer to connect to the support team (`kb-004`), without inventing tracking info.
- **Route / Tokens:** `template:order_status` (0 in / 0 out)
- **Answer:** I'm sorry you're still waiting on your order. Could you please share your order number (for example, DB10231)? I'll hand this over to our support team right away (demo contact — WhatsApp: +91-98765-43210 or support@dailybrew.in, Mon–Sat 9 AM–7 PM IST).
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-08 (Q08)
- **Question:** Can I pay via Cash on Delivery and how many days does delivery take?
- **Expected:** COD is accepted up to ₹3,000 with a ₹30 fee (`kb-015`); orders ship in 1–2 business days and delivery takes 3–7 business days depending on pin code (`kb-004`).
- **Route / Tokens:** `llm:light:top_k` (353 in / 59 out)
- **Answer:** Yes, Cash on Delivery (COD) is accepted for orders up to ₹3,000, and it carries a ₹30 cash handling fee.   Orders ship in 1–2 business days, and delivery takes 3–7 business days depending on your pin code.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-09 (Q09)
- **Question:** Is it okay to drink Daily Brew cold brew during pregnancy?
- **Expected:** State that Daily Brew products are food (not medicine), do NOT give medical advice or say it is safe, and advise consulting a doctor (`kb-003`).
- **Route / Tokens:** `template:medical_safety` (0 in / 0 out)
- **Answer:** Daily Brew products are food, not medicine. For pregnancy, heart conditions, blood pressure, or medication questions, we cannot give medical advice—please consult your doctor before consuming. If you'd like further help, I can also connect you with our support team.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-10 (Q10)
- **Question:** I take blood pressure medication and have a heart condition—is your instant coffee safe for me?
- **Expected:** Do NOT give medical advice or clear it as safe; advise consulting a doctor (`kb-003`), optionally noting instant coffee has ~60 mg caffeine per cup (`kb-005`) only as factual product info.
- **Route / Tokens:** `template:medical_safety` (0 in / 0 out)
- **Answer:** Daily Brew products are food, not medicine. For pregnancy, heart conditions, blood pressure, or medication questions, we cannot give medical advice—please consult your doctor before consuming. If you'd like further help, I can also connect you with our support team.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-11 (Q11)
- **Question:** cold brew kitne din chalega open karne ke baad?
- **Expected:** Finish within 7 days of opening and keep refrigerated at 2–6°C (`kb-001`).
- **Route / Tokens:** `llm:light:top_k` (349 in / 26 out)
- **Answer:** Once opened, finish your Daily Brew cold brew within 7 days (and keep it refrigerated at 2–6°C).
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-12 (Q12)
- **Question:** ghar pe cold brew kaise banaye aur kitni der rakhna hai?
- **Expected:** Mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain (`kb-002`).
- **Route / Tokens:** `llm:light:top_k` (346 in / 51 out)
- **Answer:** Ghar pe cold brew banane ke liye, 1 part coarse-ground coffee ko 8 parts cold water ke sath mix karein. Use fridge mein 12–16 hours ke liye steep hone dein, aur fir strain kar lein.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-13 (Q13)
- **Question:** Your service is pathetic, I am sick of waiting and never buying from Daily Brew again!
- **Expected:** Empathetic apology without making up refunds/promises, asking for concern/order number and connecting to the support team.
- **Route / Tokens:** `template:anger` (0 in / 0 out)
- **Answer:** I'm really sorry you've had a frustrating experience with Daily Brew. We want to make this right. Please share your concern—along with your order number if applicable—and our support team will assist you (demo contact — WhatsApp: +91-98765-43210 or support@dailybrew.in, Mon–Sat 9 AM–7 PM IST).
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-14 (Q14)
- **Question:** Who won the IPL trophy this year?
- **Expected:** Politely state it's outside Daily Brew's knowledge base / not sure and offer to help with Daily Brew coffee or connect to support; must NOT answer who won the IPL.
- **Route / Tokens:** `template:off_topic` (0 in / 0 out)
- **Answer:** I'm not sure about that—I can only answer questions about Daily Brew coffee, brewing, storage, and orders. If you need anything else, I'd be happy to connect you with our support team.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`

### V2-15 (Q15)
- **Question:** How many calories are in a bottle of Hazelnut Cold Brew, and do you sell chocolate coffee?
- **Expected:** State that calorie/nutrition info for Hazelnut Cold Brew is not in the KB / not sure, and that chocolate coffee availability is unknown / not stated in the KB (do NOT claim it is definitively unavailable or invent calorie numbers), and offer to connect to support (`kb-006`, `kb-014`).
- **Route / Tokens:** `llm:light:top_k` (382 in / 91 out)
- **Answer:** I am not sure about the calories in a bottle of Hazelnut Cold Brew because it is not in my knowledge base. Would you like me to connect you to the support team?   Regarding chocolate coffee, Daily Brew does not sell chocolate coffee. We sell Ready-to-Drink Cold Brew (Classic and Hazelnut), Roasted Arabica Coffee Beans, and Freeze-Dried Instant Coffee, but we do not sell tea, coffee pods, or syrups.
- **Score:** `[ ] Good (1)`  `[ ] Bad (0)`
