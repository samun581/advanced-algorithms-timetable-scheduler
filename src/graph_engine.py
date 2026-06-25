import json
from collections import defaultdict


def load_data(filepath):
    with open(filepath, "r") as f:
        return json.load(f)


def build_conflict_graph(classes):
    graph = defaultdict(set)

    for i, a in enumerate(classes):
        for b in classes[i + 1:]:
            conflict = False
            reasons  = []

            # Reason 1: same professor
            if a["professor_id"] == b["professor_id"]:
                conflict = True
                reasons.append("same professor")

            # Reason 2: overlapping student groups
            shared_groups = set(a["student_groups"]) & set(b["student_groups"])
            if shared_groups:
                conflict = True
                reasons.append(f"shared groups: {shared_groups}")

            if conflict:
                graph[a["class_id"]].add(b["class_id"])
                graph[b["class_id"]].add(a["class_id"])

    return graph


def print_conflict_graph(graph):
    print("\n── Conflict Graph (adjacency list) ──")
    for node, neighbours in sorted(graph.items()):
        print(f"  {node:<10} conflicts with: {sorted(neighbours)}")


def welsh_powell_coloring(classes, graph):
    class_ids = [c["class_id"] for c in classes]

    # Sort nodes by degree descending — most constrained nodes colored first
    sorted_nodes = sorted(class_ids, key=lambda c: len(graph[c]), reverse=True)

    print("\n── Node Degrees (determines Welsh-Powell order) ──")
    for node in sorted_nodes:
        print(f"  {node:<10} degree = {len(graph[node])}")

    color_assignment = {} 

    for node in sorted_nodes:
        # Collect colors already used by this node's neighbours
        neighbour_colors = {
            color_assignment[nb]
            for nb in graph[node]
            if nb in color_assignment
        }

        # Assign the smallest color not used by any neighbour
        color = 0
        while color in neighbour_colors:
            color += 1

        color_assignment[node] = color

    return color_assignment


def colors_to_time_slots(color_assignment):
    days  = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
    times = ["09:00", "12:00", "15:00"]
    slots = [f"{day}_{time}" for day in days for time in times]

    time_slot_assignment = {}
    for class_id, color in color_assignment.items():
        if color < len(slots):
            time_slot_assignment[class_id] = slots[color]
        else:
            # More colors needed than slots available — flag for Stage 4
            time_slot_assignment[class_id] = f"OVERFLOW_SLOT_{color}"

    return time_slot_assignment


def count_conflicts(time_slot_assignment, graph):
    conflicts = []
    checked   = set()

    for node, neighbours in graph.items():
        for nb in neighbours:
            pair = tuple(sorted([node, nb]))
            if pair in checked:
                continue
            checked.add(pair)

            if time_slot_assignment.get(node) == time_slot_assignment.get(nb):
                conflicts.append((node, nb, time_slot_assignment[node]))

    return conflicts


def count_greedy_conflicts(greedy_schedule, graph):
    slot_map  = {e["class_id"]: e["time_slot"] for e in greedy_schedule}
    conflicts = []
    checked   = set()

    for node, neighbours in graph.items():
        for nb in neighbours:
            pair = tuple(sorted([node, nb]))
            if pair in checked:
                continue
            checked.add(pair)

            if slot_map.get(node) and slot_map.get(node) == slot_map.get(nb):
                conflicts.append((node, nb, slot_map[node]))

    return conflicts


def print_results(time_slot_assignment, classes, greedy_schedule, graph):
    print("\n===== GRAPH COLORING RESULTS =====\n")
    print(f"{'Class':<10} {'Title':<28} {'Assigned Time Slot'}")
    print("-" * 60)

    for cls in sorted(classes, key=lambda c: time_slot_assignment[c["class_id"]]):
        slot = time_slot_assignment[cls["class_id"]]
        print(f"{cls['class_id']:<10} {cls['title']:<28} {slot}")

    # Verify the coloring produced zero conflicts
    remaining = count_conflicts(time_slot_assignment, graph)
    print(f"\nConflicts after graph coloring : {len(remaining)}")
    if remaining:
        for a, b, slot in remaining:
            print(f"  !! {a} and {b} both at {slot}")

    # Compare against greedy
    greedy_conflicts = count_greedy_conflicts(greedy_schedule, graph)
    print(f"Conflicts in greedy schedule   : {len(greedy_conflicts)}")
    if greedy_conflicts:
        print("  Greedy conflicts detected:")
        for a, b, slot in greedy_conflicts:
            print(f"    {a} and {b} both at {slot}")

    print(f"\nImprovement: graph coloring eliminated "
          f"{len(greedy_conflicts) - len(remaining)} conflict(s) "
          f"that the greedy approach missed.")

    return time_slot_assignment


if __name__ == "__main__":
    data  = load_data("constraints.json")

    # Load greedy results for comparison
    import greedy_solver
    time_slots      = greedy_solver.build_time_slots()
    greedy_schedule, _ = greedy_solver.run_greedy(data, time_slots)

    classes = data["classes"]
    graph   = build_conflict_graph(classes)

    print_conflict_graph(graph)

    color_assignment      = welsh_powell_coloring(classes, graph)
    time_slot_assignment  = colors_to_time_slots(color_assignment)

    print_results(time_slot_assignment, classes, greedy_schedule, graph)
