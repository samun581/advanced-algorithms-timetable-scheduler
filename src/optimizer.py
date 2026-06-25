import json
from collections import defaultdict


def load_data(filepath):
    with open(filepath, "r") as f:
        return json.load(f)


# ── STEP 1: GROUP CLASSES BY TIME SLOT ───────────────────────────────────────
# Stage 2 fixed our time slots. Now we process one slot at a time,
# assigning rooms only to the classes running in that slot.

def group_by_slot(classes, time_slot_assignment):
    slots = defaultdict(list)
    for cls in classes:
        slot = time_slot_assignment[cls["class_id"]]
        slots[slot].append(cls)
    return slots


# ── STEP 2: DYNAMIC PROGRAMMING ROOM ASSIGNMENT ──────────────────────────────
# Problem: given a list of classes and a list of rooms, assign each class
# to a room so that total wasted seats is minimised.
#
# DP state:
#   dp[i] = minimum total wasted seats when optimally assigning
#           the first i classes to rooms, given which rooms are still free
#
# Because the number of classes per slot is small (our dataset has at most 4),
# we use a bitmask to represent which rooms are still available.
# Each bit position corresponds to one room in the list.
#
# Recurrence:
#   dp[mask][i] = best (min waste) achieved after assigning class i,
#                 where mask tracks which rooms are already taken.
#
# Base case: dp[0][start] = 0  (no classes assigned yet, no waste)
# Transition: for each class i, try every free room r:
#               new_mask = mask | (1 << r)
#               dp[new_mask][i+1] = min(dp[new_mask][i+1],
#                                       dp[mask][i] + waste(class_i, room_r))

def dp_assign_rooms(classes_in_slot, rooms):
    n = len(classes_in_slot)

    # Filter to rooms that can physically fit at least one class in this slot
    # (avoids wasting DP states on obviously invalid rooms)
    usable_rooms = [
        r for r in rooms
        if r["capacity"] >= min(c["enrolled_students"] for c in classes_in_slot)
    ]

    if not usable_rooms:
        return None, float("inf")   # no feasible assignment exists

    total_masks = 1 << len(usable_rooms)   # 2^(number of rooms)

    # dp[mask] = (min_waste, assignment_list)
    # assignment_list records which room was chosen for each class so far
    INF = float("inf")
    dp  = [(INF, []) for _ in range(total_masks)]
    dp[0] = (0, [])   # base case: no rooms taken, zero waste

    for i, cls in enumerate(classes_in_slot):
        new_dp = [(INF, []) for _ in range(total_masks)]

        for mask in range(total_masks):
            current_waste, current_assignment = dp[mask]
            if current_waste == INF:
                continue   # this state is unreachable

            # Try assigning class i to each room not yet used in this mask
            for r_idx, room in enumerate(usable_rooms):
                if mask & (1 << r_idx):
                    continue   # room already taken in this mask

                # Room must fit the class
                if room["capacity"] < cls["enrolled_students"]:
                    continue

                waste    = room["capacity"] - cls["enrolled_students"]
                new_mask = mask | (1 << r_idx)
                new_waste = current_waste + waste

                # Keep this state only if it beats what we already have
                if new_waste < new_dp[new_mask][0]:
                    new_dp[new_mask] = (
                        new_waste,
                        current_assignment + [(cls["class_id"], room["room_id"], waste)]
                    )

        dp = new_dp

    # Find the mask with the minimum total waste that assigned all n classes
    best_waste      = INF
    best_assignment = []

    for mask in range(total_masks):
        waste, assignment = dp[mask]
        if len(assignment) == n and waste < best_waste:
            best_waste      = waste
            best_assignment = assignment

    return best_assignment, best_waste


# ── STEP 3: RUN DP ACROSS ALL TIME SLOTS ─────────────────────────────────────

def run_optimizer(data, time_slot_assignment):
    classes       = data["classes"]
    rooms         = data["rooms"]
    slots_map     = group_by_slot(classes, time_slot_assignment)

    full_schedule = []
    total_waste   = 0
    unassigned    = []

    for slot, slot_classes in sorted(slots_map.items()):
        assignment, waste = dp_assign_rooms(slot_classes, rooms)

        if assignment is None:
            for cls in slot_classes:
                unassigned.append(cls["class_id"])
            continue

        total_waste += waste
        for class_id, room_id, wasted in assignment:
            # Retrieve full class info for the output record
            cls_info = next(c for c in classes if c["class_id"] == class_id)
            room_info = next(r for r in rooms if r["room_id"] == room_id)
            full_schedule.append({
                "class_id":     class_id,
                "title":        cls_info["title"],
                "time_slot":    slot,
                "room_id":      room_id,
                "capacity":     room_info["capacity"],
                "enrolled":     cls_info["enrolled_students"],
                "wasted_seats": wasted,
                "professor_id": cls_info["professor_id"],
            })

    return full_schedule, unassigned, total_waste


def print_results(schedule, unassigned, total_waste, greedy_waste):
    print("\n===== DP ROOM OPTIMIZER RESULTS =====\n")
    print(f"{'Status':<12} {'Class':<10} {'Time Slot':<22} {'Room':<8} {'Note'}")
    print("-" * 70)

    for entry in sorted(schedule, key=lambda x: x["time_slot"]):
        if entry["wasted_seats"] == 0:
            note = "Perfect Fit"
        else:
            note = f"Wasted {entry['wasted_seats']} seats"
        print(f"{'Scheduled':<12} {entry['class_id']:<10} {entry['time_slot']:<22} "
              f"{entry['room_id']:<8} {note}")

    for class_id in unassigned:
        print(f"{'Unassigned':<12} {class_id:<10} {'N/A':<22} {'N/A':<8} No feasible room")

    print("-" * 70)
    print(f"\nTotal wasted seats (DP optimizer) : {total_waste}")
    print(f"Total wasted seats (greedy)       : {greedy_waste}")
    print(f"Improvement                       : {greedy_waste - total_waste} fewer wasted seats")


if __name__ == "__main__":
    import greedy_solver
    import graph_engine

    data = load_data("constraints.json")

    # Stage 1 — greedy (for waste comparison)
    time_slots = greedy_solver.build_time_slots()
    greedy_schedule, _ = greedy_solver.run_greedy(data, time_slots)
    greedy_waste = sum(e["wasted_seats"] for e in greedy_schedule)

    # Stage 2 — graph coloring (provides conflict-free time slots)
    graph = graph_engine.build_conflict_graph(data["classes"])
    color_assignment     = graph_engine.welsh_powell_coloring(data["classes"], graph)
    time_slot_assignment = graph_engine.colors_to_time_slots(color_assignment)

    # Stage 3 — DP room assignment
    schedule, unassigned, total_waste = run_optimizer(data, time_slot_assignment)
    print_results(schedule, unassigned, total_waste, greedy_waste)
