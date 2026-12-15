"""Measures for the report: retrieval accuracy, wrong price/stock claims, response time.
Run after python catalog_store.py --build :      python measure.py
"""
import time

import catalog_agent as ca
import catalog_store as cs

# (question, expected product id)  English, Roman Urdu and Urdu
QUESTIONS = [
    ("What is the price of the cotton kurta for women?", "N001"),
    ("Lawn 3 piece suit ki price kya hai?", "N002"),
    ("Do you have embroidered chiffon kurti?", "N003"),
    ("Men shalwar kameez available hai?", "N004"),
    ("Printed lawn dupatta kitne ka hai?", "N005"),
    ("Straight trouser price?", "N006"),
    ("Girls frock available?", "N007"),
    ("Boys kurta pajama for Eid, price?", "N008"),
    ("Winter khaddar suit kitne ka hai?", "N009"),
    ("Pashmina shawl hai aap ke paas?", "N010"),
    ("Abaya ki price kya hai?", "N011"),
    ("Silk hijab available hai? kitne ka?", "N012"),
    ("Do you sell denim jacket?", "N013"),
    ("Men t-shirt ki qeemat batain", "N014"),
    ("Palazzo pants price", "N015"),
    ("Formal waistcoat for wedding, how much?", "N016"),
    ("Cotton pajama set hai?", "N017"),
    ("Wool sweater available hai?", "N018"),
    ("Kids hoodie for winter price", "N019"),
    ("Sharara set kitne ka hai?", "N020"),
]


def main():
    top1 = top3 = wrong = 0
    times = []
    for q, expected in QUESTIONS:
        ids = [r["id"] for r in cs.search(q, k=3) if r["type"] == "product"]
        top1 += bool(ids) and ids[0] == expected
        top3 += expected in ids
        t = time.time()
        res = ca.answer(q)
        times.append(time.time() - t)
        allowed = {cs.products()[expected]["price"], cs.DELIVERY_FEE, cs.FREE_DELIVERY_ABOVE}
        for a, b in ca._AMOUNT.findall(res["reply"]):
            if int((a or b).replace(",", "")) not in allowed:
                wrong += 1
        time.sleep(3)  # free-tier rate limit
    n = len(QUESTIONS)
    print(f"Retrieval top-1 accuracy: {top1}/{n} = {top1 / n:.0%}")
    print(f"Retrieval top-3 accuracy: {top3}/{n} = {top3 / n:.0%}")
    print(f"Wrong price claims in sent replies: {wrong}")
    print(f"Average response time of the Catalog Agent: {sum(times) / n:.1f} s (max {max(times):.1f} s)")


if __name__ == "__main__":
    main()