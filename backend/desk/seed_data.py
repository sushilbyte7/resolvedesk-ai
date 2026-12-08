"""Realistic seed data: an Indian e-commerce support inbox.

Tickets are (name, email, city, subject, body, category, priority, status,
sentiment, assignee, days_ago, resolution_hours_or_None, agent_reply_or_None).
The first ticket mirrors the approved design mockup.
"""

ARTICLES = [
    ("Refund timelines and how refunds are paid", "billing",
     "Once a return pickup is confirmed, refunds are initiated within 24 hours. "
     "UPI and wallet refunds usually reflect in 2 to 3 working days. Card and net-banking "
     "refunds take 5 to 7 working days because the bank has to credit the amount back to the "
     "original payment method. If 7 working days have passed, ask the customer for the bank "
     "statement entry and raise it with the payments team with the refund reference number (RRN). "
     "Refunds are always sent to the original payment method; we cannot redirect a refund to a "
     "different account unless the original account is closed, in which case we reissue after "
     "verifying a cancelled cheque."),
    ("Size exchange and return pickup", "returns",
     "Size and colour exchanges are free within 15 days of delivery, as long as tags are intact "
     "and the product is unused. Book the exchange from the order page; the pickup agent brings "
     "the replacement size and takes the old one in the same visit in most pin codes. If the "
     "replacement size is out of stock, the customer can choose a refund or store credit. "
     "Reverse pickup is attempted twice; if both attempts fail, the customer can ship the item "
     "to our warehouse and we reimburse courier charges up to Rs 150 against the receipt."),
    ("GST invoice for business orders", "billing",
     "A tax invoice with GSTIN can be generated for any order from the last 12 months. Ask the "
     "customer for the GSTIN, registered business name and billing address, then generate the "
     "invoice from the order page under Invoices. The invoice is emailed as a PDF within a few "
     "minutes and also appears in the account under Downloads. GSTIN cannot be added to an "
     "invoice after the month's GSTR filing is closed, so requests for older orders may need "
     "the finance team's approval."),
    ("Changing the delivery address after ordering", "orders",
     "The delivery address can be changed free of cost until the order is packed. Once the order "
     "is shipped, we can request the courier to reroute it within the same city, but this adds "
     "1 to 2 days and is not guaranteed. Address changes to a different city after dispatch are "
     "not possible; the parcel will be returned to us and a full refund issued, and the customer "
     "can place a fresh order. Always confirm the new pin code and landmark on the ticket before "
     "updating."),
    ("App crash and checkout troubleshooting", "bug",
     "For app crashes at checkout, first ask for the app version, Android or iOS version and the "
     "exact step where it closes. Clearing the app cache and updating to the latest version fixes "
     "most checkout crashes. If payment was deducted during a crash, the amount is auto-refunded "
     "by the payment gateway within 3 to 5 working days and no ticket to the bank is needed. "
     "Collect a screen recording if possible and attach it to the engineering ticket with the "
     "device model."),
    ("Order tracking and delivery delays", "orders",
     "Every order shows live tracking from the order page once it is shipped. If tracking has not "
     "moved for 48 hours, raise a courier escalation with the AWB number. Deliveries marked "
     "'delivered' but not received must be reported within 48 hours so we can ask the courier for "
     "the delivery proof and GPS location. If the proof is invalid, we reship or refund in full. "
     "During sale periods and festivals, delivery can take 2 to 3 extra days."),
    ("Damaged, defective or wrong item received", "orders",
     "If a damaged, defective or wrong item is delivered, the customer does not need to return it "
     "before a replacement is shipped in most cases. Ask for two photos: the product showing the "
     "damage and the outer packaging with the shipping label. Once verified, offer a free "
     "replacement or a full refund including shipping charges. Wrong-item cases should also be "
     "flagged to the warehouse team with the order id so picking errors can be traced."),
    ("Account, password and OTP help", "account",
     "Password reset links are valid for 30 minutes and can be requested from the login page. "
     "OTP messages can take up to 2 minutes; ask the customer to check DND settings and that the "
     "number is not on a ported SIM. Accounts lock for 30 minutes after 5 wrong password attempts. "
     "Email and phone number can be changed from account settings after OTP verification on the "
     "new contact. We never ask for passwords or OTPs over chat, call or email."),
]

TICKETS = [
    ("Priya Sharma", "priya.sharma@gmail.com", "Delhi",
     "Refund not received after 7 days",
     "I returned the shoes on 1 December and got a message that the refund was processed. "
     "It has been 7 days and the money is still not in my bank account. Order #3917. Please check.",
     "billing", "high", "open", "frustrated", "Sushil", 0.01, None, None),
    ("Rohan Mehta", "rohan.mehta@outlook.com", "Mumbai",
     "App crashes on checkout",
     "Every time I tap Pay, the app closes. Android 14, app version 3.2.1, phone is a Pixel 7. "
     "Tried three times since morning.",
     "bug", "high", "open", "frustrated", "", 0.03, None, None),
    ("Ananya Iyer", "ananya.iyer@gmail.com", "Bengaluru",
     "Change delivery address",
     "Order #4821, I moved last week. Can you update the address to my new flat in HSR Layout "
     "before it ships? Pin code 560102.",
     "orders", "medium", "open", "neutral", "Sushil", 0.05, None, None),
    ("Vikram Singh", "vikram@singhtraders.in", "Lucknow",
     "Invoice for GST filing",
     "Need a tax invoice with our GSTIN for November orders for our CA. Business name is "
     "Singh Traders. Can you email the PDF?",
     "billing", "low", "open", "calm", "", 0.1, None, None),
    ("Sana Khan", "sana.khan@yahoo.in", "Hyderabad",
     "Size exchange — kurta",
     "Medium is tight, want to exchange for large. Is pickup possible from my home? "
     "Tags are intact, tried only once.",
     "returns", "medium", "pending", "calm", "Meera", 0.15, None,
     "Hi Sana, exchange booked. The pickup agent will bring the large size and take the "
     "medium in the same visit, tomorrow between 10am and 2pm."),
    ("Arjun Nair", "arjun.nair@gmail.com", "Kochi",
     "Marked delivered but nothing received",
     "Tracking says delivered yesterday at 4pm but I was home all day and nothing came. "
     "Order #4755. This is urgent, it was a gift.",
     "orders", "urgent", "open", "angry", "", 0.2, None, None),
    ("Kavita Desai", "kavita.desai@gmail.com", "Pune",
     "Charged twice for one order",
     "UPI payment went through twice for order #4690, Rs 1,899 deducted two times. "
     "Please refund the extra charge immediately.",
     "billing", "urgent", "pending", "angry", "Sushil", 0.3, None,
     "Hi Kavita, I can see the duplicate charge. The extra Rs 1,899 has been sent back "
     "to your UPI account; it should reflect in 2 to 3 working days."),
    ("Mohammed Faiz", "faiz.m@gmail.com", "Chennai",
     "Wrong item delivered",
     "Ordered a blue formal shirt, received a black t-shirt. Order #4612. "
     "I need the shirt for an interview on Friday.",
     "orders", "high", "open", "frustrated", "Meera", 0.4, None,
     "Hi Mohammed, sorry about the mix-up. A replacement blue shirt is being "
     "packed today and should reach you before Friday; no need to return the t-shirt first."),
    ("Ishita Bose", "ishita.bose@gmail.com", "Kolkata",
     "Return pickup not scheduled",
     "I raised a return 4 days ago for a dress, still no pickup call. Order #4508. "
     "How long will this take?",
     "returns", "medium", "open", "frustrated", "Meera", 0.5, None,
     "Hi Ishita, I have re-booked your return pickup for tomorrow morning and "
     "flagged the delay with our courier partner."),
    ("Deepak Yadav", "deepak.y@gmail.com", "Patna",
     "OTP not coming for login",
     "Trying to login since yesterday, OTP never arrives. Number is same, other apps' OTP "
     "comes fine. Please fix.",
     "bug", "high", "open", "frustrated", "Sushil", 0.6, None,
     "Hi Deepak, we found an OTP delivery issue with one carrier route and have "
     "switched your number to the backup route. Please try logging in again."),
    ("Nikhil Rao", "nikhil.rao@gmail.com", "Bengaluru",
     "Refund delayed — UPI payment",
     "Returned a jacket, pickup done 5 days ago, refund still not in my UPI account. "
     "Order #3980.",
     "billing", "high", "resolved", "frustrated", "Sushil", 6, 26,
     "Hi Nikhil, your refund of Rs 2,199 was initiated the day after pickup. UPI refunds "
     "reflect in 2 to 3 working days; it landed on the third day. Sharing the RRN here for "
     "your bank's reference."),
    ("Farah Sheikh", "farah.s@gmail.com", "Indore",
     "Refund to closed account",
     "My refund went to my old bank account which is now closed. Order #3771. "
     "What happens to my money?",
     "billing", "high", "resolved", "frustrated", "Meera", 9, 49,
     "Hi Farah, since the original account is closed, the bank returned the refund to us. "
     "We have reissued it to your new account after verifying the cancelled cheque you shared."),
    ("Gaurav Malhotra", "gaurav.m@gmail.com", "Gurugram",
     "Damaged headphones received",
     "Headphones arrived with a cracked ear cup, box was also torn. Order #4120. "
     "Want a replacement, not repair.",
     "orders", "high", "resolved", "frustrated", "Sushil", 5, 18,
     "Hi Gaurav, thanks for the photos. A free replacement is on its way and you do not "
     "need to return the damaged pair first."),
    ("Lakshmi Menon", "lakshmi.m@gmail.com", "Thrissur",
     "Exchange colour — saree",
     "The saree colour looks different from the photo, more maroon than red. "
     "Can I exchange for the green one?",
     "returns", "low", "resolved", "calm", "Meera", 7, 30,
     "Hi Lakshmi, exchange is booked for the green saree. Pickup and delivery will happen "
     "in the same visit within 3 days."),
    ("Aditya Kulkarni", "aditya.k@gmail.com", "Nagpur",
     "Order stuck in transit for 4 days",
     "Order #4302 tracking has not moved since it reached the Nagpur hub. "
     "Delivery date was yesterday.",
     "orders", "medium", "resolved", "neutral", "Sushil", 4, 22,
     "Hi Aditya, we escalated with the courier using your AWB number. The parcel was "
     "mis-sorted at the hub and is out for delivery today."),
    ("Ritu Verma", "ritu.verma@gmail.com", "Jaipur",
     "Coupon code not applying",
     "FESTIVE20 shows invalid at checkout though the banner says it is valid till Sunday. "
     "Cart value is Rs 2,450.",
     "billing", "medium", "resolved", "neutral", "Meera", 3, 6,
     "Hi Ritu, the coupon needs a minimum cart of Rs 2,999 before discount. I have added "
     "a Rs 200 credit to your account for the confusion."),
    ("Suresh Pillai", "suresh.p@gmail.com", "Thiruvananthapuram",
     "App freezing on product page",
     "Product images load but the page freezes when I scroll reviews. iPhone 13, latest app.",
     "bug", "medium", "resolved", "neutral", "Sushil", 8, 40,
     "Hi Suresh, this was a bug in version 3.2.0 with long review lists. Updating to 3.2.1 "
     "fixes it; please try and let us know."),
    ("Tanvi Joshi", "tanvi.j@gmail.com", "Ahmedabad",
     "Cancel order before dispatch",
     "Please cancel order #4419, I ordered the wrong size by mistake and already placed "
     "a new order.",
     "orders", "medium", "resolved", "calm", "Meera", 2, 3,
     "Hi Tanvi, order #4419 is cancelled and the full amount is on its way back to your "
     "card, 5 to 7 working days as per bank timelines."),
    ("Imran Ansari", "imran.a@gmail.com", "Bhopal",
     "Partial order received",
     "Ordered 3 shirts, parcel had only 2. Order #4388. The missing one is the white "
     "formal shirt, size 42.",
     "orders", "high", "resolved", "frustrated", "Sushil", 6, 34,
     "Hi Imran, sorry about that. The missing shirt was packed separately and reached you "
     "the next day; the warehouse team has been flagged."),
    ("Pooja Chawla", "pooja.c@gmail.com", "Chandigarh",
     "Return window expired",
     "I was travelling, missed the 15-day return window by 3 days. Shoes are unused with "
     "tags. Any chance of an exception?",
     "returns", "medium", "resolved", "calm", "Meera", 10, 28,
     "Hi Pooja, we have made a one-time exception and booked your return pickup for tomorrow."),
    ("Harsh Vardhan", "harsh.v@gmail.com", "Varanasi",
     "Payment failed, amount deducted",
     "Payment failed screen came but Rs 3,299 deducted from my account. Order not placed. "
     "What do I do?",
     "billing", "urgent", "resolved", "angry", "Sushil", 5, 12,
     "Hi Harsh, when payment fails after deduction, the gateway auto-refunds within 3 to 5 "
     "working days. Your refund landed on day 4; sharing the reference number here."),
    ("Divya Reddy", "divya.r@gmail.com", "Vijayawada",
     "Change email on account",
     "I no longer use my college email. How do I change the account email to my personal one?",
     "account", "low", "resolved", "calm", "Meera", 11, 20,
     "Hi Divya, you can change it from account settings; we sent an OTP to your new email "
     "to verify. Done from our side as well."),
    ("Manish Gupta", "manish.g@gmail.com", "Surat",
     "Wishlist items disappeared",
     "My wishlist had 14 items, now it shows empty after the app update. "
     "Will I get them back?",
     "account", "low", "resolved", "neutral", "Sushil", 12, 52,
     "Hi Manish, your wishlist was restored from backup after the update glitch. "
     "All 14 items should be visible now."),
    ("Shreya Patil", "shreya.p@gmail.com", "Nashik",
     "Exchange size out of stock",
     "Want to exchange sandals from 6 to 7 but size 7 shows out of stock. "
     "When will it come back?",
     "returns", "medium", "open", "neutral", "Meera", 0.8, None,
     "Hi Shreya, size 7 restocks this weekend. I have reserved a pair for your "
     "exchange and will confirm the pickup once it lands."),
]

# Canned replies (title, category, body). Agents insert and edit before sending.
MACROS = [
    ("Refund timeline", "billing",
     "Hi, your refund was initiated within 24 hours of the return pickup being "
     "confirmed. UPI and wallet refunds reflect in 2 to 3 working days; card and "
     "net-banking refunds take 5 to 7 working days as the bank credits the original "
     "payment method. If it has been longer, please share the bank statement entry "
     "and I will raise it with our payments team with the refund reference number."),
    ("Address change", "orders",
     "Hi, I can change the delivery address free of cost until the order is packed. "
     "Please confirm the new address with pin code and a nearby landmark, and I will "
     "update it on the order right away. Once shipped, rerouting within the same city "
     "takes 1 to 2 extra days and is not guaranteed."),
    ("Exchange pickup", "returns",
     "Hi, your size exchange is booked. The pickup agent will bring the replacement "
     "size and take the old one in the same visit in most pin codes — please keep the "
     "tags intact and the product unused. If the replacement size is out of stock, you "
     "can choose a refund or store credit instead."),
    ("GST invoice", "billing",
     "Hi, please share your GSTIN, registered business name and billing address, and "
     "I will generate the tax invoice for your order. It is emailed as a PDF within a "
     "few minutes and also appears in your account under Downloads. Invoices can be "
     "generated for orders from the last 12 months."),
    ("App crash steps", "bug",
     "Hi, sorry about the crash. Please update the app to the latest version and clear "
     "the app cache once — that fixes most checkout crashes. If payment was deducted "
     "during the crash, the gateway auto-refunds it within 3 to 5 working days. If it "
     "still closes, tell me your app version, phone model and the exact step where it "
     "happens, and I will pass it to engineering."),
]

# CSAT ratings for the resolved seed tickets, in seed order.
CSAT_SEED = [5, 4, 5, 5, 4, 5, 3, 5, 4, 5, 4, 5, 4]

# Past customer-page questions: (question, outcome, confidence).
# Deflected = the instant KB answer solved it, no ticket was created.
CUSTOMER_ASKS_SEED = [
    ("How long does a card refund take to come back?", "deflected", 0.61),
    ("Can I exchange my kurta size for free?", "deflected", 0.58),
    ("How do I get a GST invoice for my business order?", "deflected", 0.66),
    ("I forgot my password, how long is the reset link valid?", "deflected", 0.55),
    ("Can I change my delivery address after ordering?", "deflected", 0.59),
    ("My refund still has not come after 10 days, order 3917", "ticket_created", 0.52),
    ("The shoes I received are torn and the box was open", "ticket_created", 0.49),
    ("Do you deliver to my village pin code 841226?", "ticket_created", 0.31),
]
