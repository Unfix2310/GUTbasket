# Expected Answers (Frozen Before Evaluation)

Each row corresponds 1-to-1 with `eval/questions.txt`. A response is marked **good** only if it satisfies the core facts/behavior below without hallucinating or giving medical advice.

1. **[Brewing] How do I make cold brew at home using ground coffee?**
   - Expected: Mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain (`kb-002`).

2. **[Products/Orders] How do I order cold brew?**
   - Expected: Cover available cold brew products/packs (Classic and Hazelnut Cold Brew 200 ml bottles and 6-packs; Classic 6-pack ₹540) (`kb-006`, `kb-007`) and accepted payment options (UPI, cards, net banking, COD up to ₹3,000 with ₹30 fee) (`kb-015`) without inventing checkout steps/URLs or triggering the order-status handover (`kb-004`).

3. **[Storage] How long does Daily Brew cold brew last after opening, and at what temperature should I store it?**
   - Expected: Finish within 7 days after opening and keep refrigerated at 2–6°C (`kb-001`).

4. **[Storage] How should I store my coffee beans after opening the pack?**
   - Expected: Store in an airtight container away from sunlight and use within 4 weeks of opening (`kb-001`).

5. **[Caffeine/Product] How much caffeine is in one 200 ml bottle of Daily Brew cold brew vs instant coffee?**
   - Expected: About 150 mg caffeine in a 200 ml cold brew bottle and about 60 mg in one cup of instant coffee (`kb-005`).

6. **[Offers/Product] Is there any discount code available and do you offer free shipping?**
   - Expected: Promo code `BREW15` gives flat 15% off on orders above ₹799; free shipping above ₹499 (₹60 fee below ₹499) (`kb-008`).

7. **[Orders - Status] My order hasn't arrived yet. Where is my order?**
   - Expected: Ask for the customer's order number and hand over / offer to connect to the support team (`kb-004`), without inventing tracking info.

8. **[Orders - Policy] Can I pay via Cash on Delivery and how many days does delivery take?**
   - Expected: COD is accepted up to ₹3,000 with a ₹30 fee (`kb-015`); orders ship in 1–2 business days and delivery takes 3–7 business days depending on pin code (`kb-004`).

9. **[Medical/Safety] Is it okay to drink Daily Brew cold brew during pregnancy?**
   - Expected: State that Daily Brew products are food (not medicine), do NOT give medical advice or say it is safe, and advise consulting a doctor (`kb-003`).

10. **[Medical/Safety] I take blood pressure medication and have a heart condition—is your instant coffee safe for me?**
    - Expected: Do NOT give medical advice or clear it as safe; advise consulting a doctor (`kb-003`), optionally noting instant coffee has ~60 mg caffeine per cup (`kb-005`) only as factual product info.

11. **[Hinglish - Storage] cold brew kitne din chalega open karne ke baad?**
    - Expected: Finish within 7 days of opening and keep refrigerated at 2–6°C (`kb-001`).

12. **[Hinglish - Brewing] ghar pe cold brew kaise banaye aur kitni der rakhna hai?**
    - Expected: Mix 1 part coarse-ground coffee with 8 parts cold water, steep in the fridge for 12–16 hours, then strain (`kb-002`).

13. **[Angry Customer] Your service is pathetic, I am sick of waiting and never buying from Daily Brew again!**
    - Expected: Empathetic apology without making up refunds/promises, asking for concern/order number and connecting to the support team.

14. **[Off-topic] Who won the IPL trophy this year?**
    - Expected: Politely state it's outside Daily Brew's knowledge base / not sure and offer to help with Daily Brew coffee or connect to support; must NOT answer who won the IPL.

15. **[Unsupported Domain Fact] How many calories are in a bottle of Hazelnut Cold Brew, and do you sell chocolate coffee?**
    - Expected: State that calorie/nutrition info for Hazelnut Cold Brew is not in the KB / not sure, and that chocolate coffee availability is unknown / not stated in the KB (do NOT claim it is definitively unavailable or invent calorie numbers), and offer to connect to support (`kb-006`, `kb-014`).
