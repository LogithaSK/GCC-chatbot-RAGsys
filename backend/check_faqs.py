from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent
FAQ_PATH = BASE_DIR / "data" / "faqs.json"

with open(FAQ_PATH, "r", encoding="utf-8") as file:
    faqs = json.load(file)

print("Total records:", len(faqs))

print("\nMissing questions:")
for faq in faqs:
    if not faq.get("question", "").strip():
        print(faq["faq_id"])

print("\nMissing answers:")
for faq in faqs:
    if not faq.get("answer", "").strip():
        print(faq["faq_id"])

print("\nDuplicate IDs:")
ids = [faq["faq_id"] for faq in faqs]

if len(ids) != len(set(ids)):
    print("Duplicate IDs found!")
else:
    print("No duplicate IDs.")

print("\nRecords grouped by category:")

categories = {}

for faq in faqs:
    category = faq.get("category") or "Uncategorized"
    categories[category] = categories.get(category, 0) + 1

for category, count in categories.items():
    print(f"{category}: {count}")

print("\nFirst 10 questions:")

for faq in faqs[:10]:
    print(f"\n{faq['faq_id']}")
    print("Category:", faq["category"])
    print("Question:", faq["question"])
    print("Answer:", faq["answer"][:150])