def merge_sorted(a, b, key=lambda x: x):
    result = []
    i, j = 0, 0
    while i < len(a) and j < len(b):
        if key(a[i]) <= key(b[j]):
            result.append(a[i])
            i += 1
        else:
            result.append(b[j])
            j += 1
    result.extend(a[i:])
    result.extend(b[j:])
    return result


def second_highest_fare(fares):
    highest = None
    second = None
    for f in fares:
        if highest is None or f > highest:
            second = highest
            highest = f
        elif f != highest and (second is None or f > second):
            second = f
    return second


def duplicate_bookings(bookings):
    counts = {}
    for b in bookings:
        key = (b["passenger_id"], b["trip_id"])
        counts[key] = counts.get(key, 0) + 1
    return sorted(k for k, v in counts.items() if v > 1)


def pairs_for_budget_nested(fares, budget):
    pairs = []
    comparisons = 0
    for i in range(len(fares)):
        for j in range(i + 1, len(fares)):
            comparisons += 1
            if fares[i] + fares[j] == budget:
                pairs.append((i, j))
    return pairs, comparisons


def pairs_for_budget_hashed(fares, budget):
    seen = {}
    pairs = []
    lookups = 0
    for j, fare in enumerate(fares):
        complement = budget - fare
        lookups += 1
        if complement in seen:
            for i in seen[complement]:
                pairs.append((i, j))
        if fare not in seen:
            seen[fare] = []
        seen[fare].append(j)
    pairs.sort()
    return pairs, lookups


def cosine_similarity(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = sum(x * x for x in a) ** 0.5
    mag_b = sum(x * x for x in b) ** 0.5
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0
    return dot / (mag_a * mag_b)
