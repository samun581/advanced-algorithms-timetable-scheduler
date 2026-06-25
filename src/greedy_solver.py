import json


def load_data(filepath):
    with open(filepath, "r") as f:
        return json.load(f)


def build_time_slots():
    # Simple fixed grid: 5 days x 3 slots per day
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    times = ["09:00", "12:00", "15:00"]
    return [f"{day}_{time}" for day in days for time in times]


def sort_classes_by_difficulty(classes):
    return sorted(classes, key=lambda c: c["enrolled_students"], reverse=True)


def run_greedy(data, time_slots):
    classes   = sort_classes_by_difficulty(data["classes"])
    rooms     = data["rooms"]

    # These track what is already booked at each time slot
    room_bookings      = {}
    professor_bookings = {}

    schedule   = []
    unscheduled = []

    for cls in classes:
        placed = False

        for slot in time_slots:
            booked_rooms = room_bookings.get(slot, set())
            booked_profs = professor_bookings.get(slot, set())

            # Check 1: professor already teaching in this slot?
            if cls["professor_id"] in booked_profs:
                continue

            # Try every room for this slot
            for room in rooms:
                # Check 2: room already taken in this slot?
                if room["room_id"] in booked_rooms:
                    continue

                # Check 3: room big enough for enrolled students?
                if room["capacity"] < cls["enrolled_students"]:
                    continue

                # All checks passed — assign this class
                wasted = room["capacity"] - cls["enrolled_students"]

                schedule.append({
                    "class_id":    cls["class_id"],
                    "title":       cls["title"],
                    "time_slot":   slot,
                    "room_id":     room["room_id"],
                    "capacity":    room["capacity"],
                    "enrolled":    cls["enrolled_students"],
                    "wasted_seats": wasted,
                    "professor_id": cls["professor_id"],
                })

                
                room_bookings.setdefault(slot, set()).add(room["room_id"])
                professor_bookings.setdefault(slot, set()).add(cls["professor_id"])

                placed = True
                break   # stop trying rooms once one works

            if placed:
                break   # stop trying slots once class is assigned

        if not placed:
            unscheduled.append(cls["class_id"])

    return schedule, unscheduled


def print_results(schedule, unscheduled):
    print("\n===== GREEDY SCHEDULER RESULTS =====\n")
    print(f"{'Status':<12} {'Class':<10} {'Time Slot':<22} {'Room':<8} {'Note'}")
    print("-" * 70)

    for entry in sorted(schedule, key=lambda x: x["time_slot"]):
        if entry["wasted_seats"] == 0:
            note = "Perfect Fit"
        else:
            note = f"Wasted {entry['wasted_seats']} seats"

        print(f"{'Scheduled':<12} {entry['class_id']:<10} {entry['time_slot']:<22} "
              f"{entry['room_id']:<8} {note}")

    for class_id in unscheduled:
        print(f"{'Unscheduled':<12} {class_id:<10} {'N/A':<22} {'N/A':<8} Needs manual review")

    print("-" * 70)
    print(f"\nTotal scheduled  : {len(schedule)}")
    print(f"Total unscheduled: {len(unscheduled)}")
    total_waste = sum(e["wasted_seats"] for e in schedule)
    print(f"Total wasted seats across all rooms: {total_waste}")


if __name__ == "__main__":
    data       = load_data("constraints.json")
    time_slots = build_time_slots()
    schedule, unscheduled = run_greedy(data, time_slots)
    print_results(schedule, unscheduled)
