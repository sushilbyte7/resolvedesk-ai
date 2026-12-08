"""Fixed evaluation set for the AI-quality page.

Each item is a customer-style question, the article that should ground the
answer, and a ground-truth answer written from that article. Questions are
deliberately worded the way customers write, not copied from article text,
so retrieval has to match meaning rather than keywords.
"""

EVAL_SET = [
    {
        "question": "My money back has not come to my bank even after a week. How long does it take?",
        "expected_article": "Refund timelines and how refunds are paid",
        "ground_truth": "Card and net-banking refunds take 5 to 7 working days because the bank credits the original payment method. UPI and wallet refunds take 2 to 3 working days. If 7 working days have passed, share the bank statement entry so it can be raised with the payments team using the refund reference number.",
    },
    {
        "question": "Can you send my refund to a different bank account than the one I paid from?",
        "expected_article": "Refund timelines and how refunds are paid",
        "ground_truth": "Refunds are always sent to the original payment method. They cannot be redirected to a different account unless the original account is closed, in which case the refund is reissued after verifying a cancelled cheque.",
    },
    {
        "question": "The kurta is tight on me. Can I get a bigger size without paying extra?",
        "expected_article": "Size exchange and return pickup",
        "ground_truth": "Size and colour exchanges are free within 15 days of delivery if tags are intact and the product is unused. The pickup agent brings the replacement size and takes the old one in the same visit in most pin codes.",
    },
    {
        "question": "Nobody came to collect my return and the pickup failed twice. What now?",
        "expected_article": "Size exchange and return pickup",
        "ground_truth": "Reverse pickup is attempted twice. If both attempts fail, the customer can ship the item to the warehouse and courier charges up to Rs 150 are reimbursed against the receipt.",
    },
    {
        "question": "I need a bill with my company's tax number for filing. How do I get it?",
        "expected_article": "GST invoice for business orders",
        "ground_truth": "A tax invoice with GSTIN can be generated for any order from the last 12 months using the GSTIN, registered business name and billing address. It is emailed as a PDF within a few minutes and appears under Downloads in the account.",
    },
    {
        "question": "I shifted house after ordering. Can the parcel come to my new place?",
        "expected_article": "Changing the delivery address after ordering",
        "ground_truth": "The delivery address can be changed free until the order is packed. After shipping, rerouting within the same city can be requested but adds 1 to 2 days and is not guaranteed. Address changes to a different city after dispatch are not possible; the parcel returns and a full refund is issued.",
    },
    {
        "question": "The application shuts down whenever I try to pay. Money also got cut once.",
        "expected_article": "App crash and checkout troubleshooting",
        "ground_truth": "Clearing the app cache and updating to the latest version fixes most checkout crashes. If payment was deducted during a crash, the payment gateway auto-refunds it within 3 to 5 working days. The app version, phone OS version and the exact step where it closes help engineering.",
    },
    {
        "question": "Tracking says my package was delivered but I never got anything.",
        "expected_article": "Order tracking and delivery delays",
        "ground_truth": "Deliveries marked delivered but not received must be reported within 48 hours so the courier can share delivery proof and GPS location. If the proof is invalid, the order is reshipped or refunded in full.",
    },
    {
        "question": "My order has been stuck at the hub for three days with no movement.",
        "expected_article": "Order tracking and delivery delays",
        "ground_truth": "If tracking has not moved for 48 hours, a courier escalation is raised with the AWB number. During sale periods and festivals, delivery can take 2 to 3 extra days.",
    },
    {
        "question": "The headphones arrived broken and the box was torn. Do I send them back first?",
        "expected_article": "Damaged, defective or wrong item received",
        "ground_truth": "For a damaged, defective or wrong item, the customer usually does not need to return it before a replacement is shipped. Two photos are needed: the product showing the damage and the outer packaging with the shipping label. Then a free replacement or a full refund including shipping is offered.",
    },
    {
        "question": "You sent me a black t-shirt instead of the blue shirt I ordered.",
        "expected_article": "Damaged, defective or wrong item received",
        "ground_truth": "A wrong item gets a free replacement or a full refund including shipping charges after photo verification. Wrong-item cases are also flagged to the warehouse team with the order id so picking errors can be traced.",
    },
    {
        "question": "The one-time code for signing in never reaches my phone.",
        "expected_article": "Account, password and OTP help",
        "ground_truth": "OTP messages can take up to 2 minutes. Check DND settings and that the number is not on a ported SIM. Password reset links are valid for 30 minutes, and accounts lock for 30 minutes after 5 wrong password attempts.",
    },
    {
        "question": "How do I change the mobile number on my account?",
        "expected_article": "Account, password and OTP help",
        "ground_truth": "Email and phone number can be changed from account settings after OTP verification on the new contact. Passwords and OTPs are never asked for over chat, call or email.",
    },
    {
        "question": "The bigger size I want is sold out. What are my options for exchange?",
        "expected_article": "Size exchange and return pickup",
        "ground_truth": "If the replacement size is out of stock, the customer can choose a refund or store credit instead of the exchange.",
    },
]
