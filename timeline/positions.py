from utils.media_rules import POSITIONS


def beats_covering(durations, index, length):
    """How many beat durations from `index` come closest to `length`, and their total."""
    covered = 0.0
    used = 0
    while index + used < len(durations):
        covered += durations[index + used]
        used += 1
        if covered >= length:
            break

    if used > 1 and length - (covered - durations[index + used - 1]) < covered - length:
        used -= 1
        covered -= durations[index + used]

    return used, covered


def consume(durations, index, items, lengths):
    """Beat index after placing `items` from `index`: a whole video spans the beats it
    covers (lengths[file] is its length), every other item takes one beat slot."""
    for item in items:
        if lengths.get(item) is None:
            index += 1
        else:
            index += max(beats_covering(durations, index, lengths[item])[0], 1)
    return index


def fit(durations, start, items, lengths, limit):
    """Longest prefix of `items` that, placed from `start`, ends no later than `limit`."""
    kept = list(items)
    while kept and consume(durations, start, kept, lengths) > limit:
        kept.pop()
    return kept, list(items)[len(kept):]


def plan_positions(durations, groups, lengths):
    """
    Where pinned media goes on the beat grid: ([(beat index, [files])], [files that did not fit]).

    groups = {"intro": [...], "middle": [...], "outro": [...]}. The intro starts at the
    first beat, the outro ends at the last, and the middle block is centred in the music.
    """
    count = len(durations)
    plan, dropped = [], []

    intro, extra = fit(durations, 0, groups.get("intro", []), lengths, count)
    dropped += extra
    cursor = consume(durations, 0, intro, lengths)
    if intro:
        plan.append((0, intro))

    outro, extra = fit(durations, cursor, groups.get("outro", []), lengths, count)
    dropped += extra
    outro_start = count
    if outro:
        outro_start = next(
            (i for i in range(cursor, count) if consume(durations, i, outro, lengths) >= count),
            cursor,
        )

    middle, extra = fit(durations, cursor, groups.get("middle", []), lengths, outro_start)
    dropped += extra
    if middle:
        total = sum(durations)
        best = None
        for i in range(cursor, outro_start):
            end = consume(durations, i, middle, lengths)
            if end > outro_start:
                break
            centre = sum(durations[:i]) + sum(durations[i:end]) / 2
            if best is None or abs(centre - total / 2) < best[0]:
                best = (abs(centre - total / 2), i)
        if best is None:
            dropped += middle
        else:
            plan.append((best[1], middle))

    if outro:
        plan.append((outro_start, outro))
    return sorted(plan), dropped
