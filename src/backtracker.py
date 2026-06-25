import json
from collections import defaultdict


def load_data(filepath):
    with open(filepath, "r") as f:
        return json.load(f)


# ── STEP 1: BUILD CONFLICT SET ────────────────────────────────────────────────
# Same logic as graph_engine, but we only need a fast lookup here —
# "do class A and class B conflict?" — so a set of frozen pairs is enough.

def build_conflict_set(classes):
    conflicts = set()
    for i, a in enumerate(classes):
        for b in classes[i + 1:]:
            if a["professor_id"] == b["professor_id"]:
                conflicts.add((a["class_id"], b["class_id"]))
            elif set(a["student_groups"]) & set(b["student_groups"]):
                conflicts.add((a["class_id"], b["class_id"]))
    return conflicts


def classes_conflict(a_id, b_id, conflict_set):
    return (a_id, b_id) in conflict_set or (b_id, a_id) in conflict_set


# ── STEP 2: PRUNING HELPERS ───────────────────────────────────────────────────
# Each check below lets the backtracker abandon a branch early
# rather than exploring assignments that are guaranteed to fail.

def slot_is_safe(class_id, slot, assignment, conflict_set):
    """Pruning rule 1: no conflicting class already occupies this slot."""
    for assigned_id, assigned_slot, _ in assignment:
        if assigned_slot == slot:
            if classes_conflict(class_id, assigned_id, conflict_set):
                return False
    return True


def room_is_free(room_id, slot, assignment):
    """Pruning rule 2: the room is not already taken in this slot."""
    for _, assigned_slot, assigned_room in assignment:
        if assigned_slot == slot and assigned_room == room_id:
            return False
    return True


def professor_is_free(professor_id, slot, assignment, classes):
    """Pruning rule 3: the professor is not already teaching in this slot."""
    prof_map = {c["class_id"]: c["professor_id"] for c in classes}
    for assigned_id, assigned_slot, _ in assignment:
        if assigned_slot == slot and prof_map.get(assigned_id) == professor_id:
            return False
    return True


# ── STEP 3: RECURSIVE BACKTRACKER ────────────────────────────────────────────
# We sort classes hardest-first (most conflicts + most students) so the
# backtracker hits dead ends quickly and backtracks early rather than late.
# This is the most impactful pruning strategy for this type of problem.

def sort_by_difficulty(classes, conflict_set):
    def difficulty(cls):
        conflict_count = sum(
            1 for other in classes
            if other["class_id"] != cls["class_id"]
            and classes_conflict(cls["class_id"], other["class_id"], conflict_set)
        )
        return (conflict_count, cls["enrolled_students"])

    return sorted(classes, key=difficulty, reverse=True)


def backtrack(index, classes, rooms, time_slots, assignment, conflict_set,
              best_state):
    """
    Recursively assign classes to (slot, room) pairs.

    index        — which class we are currently trying to assign
    assignment   — list of (class_id, slot, room_id) confirmed so far
    best_state   — mutable dict holding the best (most classes assigned)
                   solution found so far, used for 'best effort' reporting
    """

    # Update best effort whenever we improve on previous attempts
    if len(assignment) > len(best_state["assignment"]):
        best_state["assignment"] = list(assignment)

    # Base case: all classes assigned — complete solution found
    if index == len(classes):
        return True

    cls = classes[index]

    for slot in time_slots:
        # Pruning rule 1: time slot causes a class conflict
        if not slot_is_safe(cls["class_id"], slot, assignment, conflict_set):
            continue

        # Pruning rule 3: professor double-booked in this slot
        if not professor_is_free(cls["professor_id"], slot, assignment, classes):
            continue

        for room in rooms:
            # Pruning rule 4: room too small
            if room["capacity"] < cls["enrolled_students"]:
                continue

            # Pruning rule 2: room already taken in this slot
            if not room_is_free(room["room_id"], slot, assignment):
                continue

            # All checks passed — try this assignment
            assignment.append((cls["class_id"], slot, room["room_id"]))

            if backtrack(index + 1, classes, rooms, time_slots,
                         assignment, conflict_set, best_state):
                return True   # solution found down this path — propagate up

            # This path failed — undo and try the next option
            assignment.pop()

    # No valid (slot, room) found for this class — signal backtrack
    return False


# ── STEP 4: RUN AND REPORT ────────────────────────────────────────────────────

def run_backtracker(data):
    classes    = data["classes"]
    rooms      = data["rooms"]
    time_slots = [
        f"{day}_{time}"
        for day  in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
        for time in ["09:00", "12:00", "15:00"]
    ]

    conflict_set     = build_conflict_set(classes)
    ordered_classes  = sort_by_difficulty(classes, conflict_set)
    assignment       = []
    best_state       = {"assignment": []}

    solved = backtrack(0, ordered_classes, rooms, time_slots,
                       assignment, conflict_set, best_state)

    return solved, best_state["assignment"], classes, rooms


def print_results(solved, assignment, classes, rooms):
    class_map = {c["class_id"]: c for c in classes}
    room_map  = {r["room_id"]: r for r in rooms}
    assigned_ids = {a[0] for a in assignment}

    print("\n===== BACKTRACKER RESULTS =====\n")
    print(f"Complete solution found: {'YES' if solved else 'NO (best effort below)'}\n")
    print(f"{'Status':<12} {'Class':<10} {'Time Slot':<22} {'Room':<8} {'Note'}")
    print("-" * 70)

    for class_id, slot, room_id in sorted(assignment, key=lambda x: x[1]):
        cls  = class_map[class_id]
        room = room_map[room_id]
        wasted = room["capacity"] - cls["enrolled_students"]
        note   = "Perfect Fit" if wasted == 0 else f"Wasted {wasted} seats"
        print(f"{'Scheduled':<12} {class_id:<10} {slot:<22} {room_id:<8} {note}")

    unscheduled = [c for c in classes if c["class_id"] not in assigned_ids]
    for cls in unscheduled:
        print(f"{'Unscheduled':<12} {cls['class_id']:<10} {'N/A':<22} {'N/A':<8} "
              f"Flagged for manual review")

    print("-" * 70)
    print(f"\nScheduled  : {len(assignment)}")
    print(f"Unscheduled: {len(unscheduled)}")

    if unscheduled:
        print("\n── Conflict Report (classes that could not be placed) ──")
        conflict_set = build_conflict_set(classes)
        for cls in unscheduled:
            blockers = [
                other["class_id"] for other in classes
                if other["class_id"] != cls["class_id"]
                and classes_conflict(cls["class_id"], other["class_id"], conflict_set)
            ]
            print(f"  {cls['class_id']}: conflicts with {blockers} "
                  f"| {cls['enrolled_students']} students need a room of that size")

    return unscheduled


if __name__ == "__main__":
    data = load_data("constraints.json")
    solved, assignment, classes, rooms = run_backtracker(data)
    print_results(solved, assignment, classes, rooms)
