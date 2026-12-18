from app import Question, ask

cases = [
    ("Cancellation deadline", "cancellation.md", "packs"),
    ("Gift cards", "gifts.md", "12 months"),
    ("Download invoices", "invoices.md", "purchase history"),
    ("Warranty claims", "warranty.md", "one year"),
    ("Store pickup", "pickup.md", "five days"),
    ("Discount codes", "discounts.md", "one promotion"),
    ("Missing items", "missing.md", "72 hours"),
    ("Change address", "address.md", "before dispatch"),
    ("Electronics", "electronics.md", "accessories"),
    ("Subscriptions", "subscriptions.md", "monthly"),
    ("How long does standard shipping take?", "shipping.md", "3 to 5"),
    ("Can I return this?", "returns.md", "30 days"),
    ("My package is damaged", "damage.md", "48 hours"),
    ("How fast are refunds?", "refunds.md", "7 business days"),
    ("Are size exchanges free?", "exchange.md", "free"),
    ("East revenue", "orders", "200.00"),
    ("West orders", "orders", "1.00"),
    ("Average sales east", "orders", "100.00"),
]

if __name__ == "__main__":
    hits = 0
    for question, source, value in cases:
        result = ask(Question(session="evaluation", question=question))
        references = [
            s if isinstance(s, str) else s["table"] for s in result["sources"]
        ]
        ok = source in references and value in result["answer"]
        hits += ok
        print("PASS" if ok else "FAIL", question)
    print(f"{hits}/{len(cases)} checks passed")
    raise SystemExit(int(hits != len(cases)))
