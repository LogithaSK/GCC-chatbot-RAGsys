
from repositories.complaint_repository import get_complaint_by_number


complaint_number = "GCC-2026-000001"

result = get_complaint_by_number(complaint_number)

if result:

    print("\n========== COMPLAINT DETAILS ==========")

    print("Complaint Number:", result["complaint_number"])
    print("Title:", result["title"])
    print("Description:", result["description"])
    print("Sector:", result["sector_name"])
    print("Department:", result["department_name"])
    print("Location:", result["location_text"])
    print("Zone:", result["zone"])
    print("Ward:", result["ward"])
    print("Priority:", result["priority"])
    print("Status:", result["status"])
    print("Submitted:", result["submitted_at"])
    print("Last Updated:", result["last_updated_at"])

    print("\n========== STATUS HISTORY ==========")

    for item in result["status_history"]:

        print(
            f'{item["old_status"]} -> {item["new_status"]}'
            f' | {item["changed_at"]}'
            f' | {item["remarks"]}'
        )

else:

    print("\nNo complaint found for:", complaint_number)
