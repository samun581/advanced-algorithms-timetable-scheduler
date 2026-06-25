import json
import greedy_solver
import graph_engine
import optimizer
import backtracker


def load_data(filepath):
    with open(filepath, "r") as f:
        return json.load(f)


def print_header(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def run_pipeline(data):

    # ── STAGE 1: GREEDY BASELINE ──────────────────────────────────────────
    print_header("STAGE 1 — Greedy Baseline")

    time_slots = greedy_solver.build_time_slots()
    greedy_schedule, greedy_unscheduled = greedy_solver.run_greedy(data, time_slots)
    greedy_waste = sum(e["wasted_seats"] for e in greedy_schedule)

    print(f"\n{'Status':<12} {'Class':<10} {'Time Slot':<22} {'Room':<8} {'Note'}")
    print("-" * 70)
    for entry in sorted(greedy_schedule, key=lambda x: x["time_slot"]):
        note = "Perfect Fit" if entry["wasted_seats"] == 0 \
               else f"Wasted {entry['wasted_seats']} seats"
        print(f"{'Scheduled':<12} {entry['class_id']:<10} "
              f"{entry['time_slot']:<22} {entry['room_id']:<8} {note}")
    for cid in greedy_unscheduled:
        print(f"{'Unscheduled':<12} {cid:<10} {'N/A':<22} {'N/A':<8} Needs manual review")

    print(f"\nScheduled: {len(greedy_schedule)} | "
          f"Unscheduled: {len(greedy_unscheduled)} | "
          f"Total wasted seats: {greedy_waste}")

    # ── STAGE 2: GRAPH COLORING ───────────────────────────────────────────
    print_header("STAGE 2 — Graph Coloring (Conflict-Free Time Slots)")

    graph = graph_engine.build_conflict_graph(data["classes"])
    color_assignment     = graph_engine.welsh_powell_coloring(data["classes"], graph)
    time_slot_assignment = graph_engine.colors_to_time_slots(color_assignment)

    greedy_conflicts = graph_engine.count_greedy_conflicts(greedy_schedule, graph)
    post_gc_conflicts = graph_engine.count_conflicts(time_slot_assignment, graph)

    print(f"\n{'Class':<10} {'Title':<28} {'Time Slot'}")
    print("-" * 60)
    for cls in sorted(data["classes"], key=lambda c: time_slot_assignment[c["class_id"]]):
        print(f"{cls['class_id']:<10} {cls['title']:<28} "
              f"{time_slot_assignment[cls['class_id']]}")

    print(f"\nConflicts in greedy schedule  : {len(greedy_conflicts)}")
    print(f"Conflicts after graph coloring: {len(post_gc_conflicts)}")
    print(f"Improvement: {len(greedy_conflicts) - len(post_gc_conflicts)} "
          f"conflict(s) eliminated")

    # ── STAGE 3: DP ROOM OPTIMIZER ───────────────────────────────────────
    print_header("STAGE 3 — DP Room Optimizer (Minimise Wasted Seats)")

    dp_schedule, dp_unassigned, dp_waste = optimizer.run_optimizer(
        data, time_slot_assignment
    )

    print(f"\n{'Status':<12} {'Class':<10} {'Time Slot':<22} {'Room':<8} {'Note'}")
    print("-" * 70)
    for entry in sorted(dp_schedule, key=lambda x: x["time_slot"]):
        note = "Perfect Fit" if entry["wasted_seats"] == 0 \
               else f"Wasted {entry['wasted_seats']} seats"
        print(f"{'Scheduled':<12} {entry['class_id']:<10} "
              f"{entry['time_slot']:<22} {entry['room_id']:<8} {note}")
    for cid in dp_unassigned:
        print(f"{'Unassigned':<12} {cid:<10} {'N/A':<22} {'N/A':<8} No feasible room")

    print(f"\nGreedy wasted seats : {greedy_waste}")
    print(f"DP wasted seats     : {dp_waste}")
    print(f"Improvement         : {greedy_waste - dp_waste} fewer wasted seats "
          f"({round((greedy_waste - dp_waste) / greedy_waste * 100)}%)")

    # ── STAGE 4: BACKTRACKER ─────────────────────────────────────────────
    print_header("STAGE 4 — Backtracker (Best-Effort Complete Schedule)")

    solved, bt_assignment, classes, rooms = backtracker.run_backtracker(data)
    bt_unscheduled = backtracker.print_results(solved, bt_assignment, classes, rooms)

    # ── FINAL CONFLICT REPORT ─────────────────────────────────────────────
    print_header("FINAL CONFLICT REPORT")

    if not bt_unscheduled:
        print("\nAll classes successfully scheduled. No manual intervention required.")
    else:
        print(f"\n{len(bt_unscheduled)} class(es) could not be scheduled "
              f"and require manual review:\n")
        conflict_set = backtracker.build_conflict_set(classes)
        for cls in bt_unscheduled:
            blockers = [
                other["class_id"] for other in classes
                if other["class_id"] != cls["class_id"]
                and backtracker.classes_conflict(
                    cls["class_id"], other["class_id"], conflict_set)
            ]
            print(f"  {cls['class_id']:<10} | {cls['enrolled_students']} students "
                  f"| Conflicts with: {blockers}")
        print("\nManual Fix Suggestions:")
        print("  1. Split oversized groups into smaller sections")
        print("  2. Negotiate alternative availability with the professor")
        print("  3. Add a new time slot or room to the constraints.json")


if __name__ == "__main__":
    data = load_data("data/constraints.json")
    run_pipeline(data)
