"""Reading charts review. Spacing is a product rule, not a fitted recall model."""
from __future__ import annotations

from .learner import require

HOUR = 3600
DAYS = (1, 3, 7, 14, 28)


def schedule(history, now):
    """Only a due review can extend the interval. More practice cannot bury a miss."""
    due, streak = {}, {}
    for row in history:
        skill, when = row['skill'], row['when']
        if skill not in QUESTIONS or when > now or type(row.get('correct')) is not bool:
            continue
        was_due = skill in due and when >= due[skill]
        review = row['kind'] == 'revision'
        if review and not was_due and skill in due:
            continue  # duplicate or stale review
        if row['correct'] and row.get('helped') is False:
            if not review and skill in due:
                continue
            streak[skill] = min(streak.get(skill, -1) + 1, len(DAYS) - 1)
            due[skill] = when + DAYS[streak[skill]] * 24 * HOUR
        else:
            streak[skill] = -1
            next_check = when + (12 if row['correct'] else 6) * HOUR
            due[skill] = next_check if review else min(due.get(skill, next_check), next_check)
    return [dict(skill=s, due=due[s]) for s in sorted(due, key=lambda s: (due[s], s))]


# Each pair alternates the operation as well as the figures. Answers are
# reconstructed from the server's item id and never shipped with the prompt.
def _baseline(n):
    base = 30 + 5 * (n // 2)
    multiple = 2 + n // 2 % 3
    a, b = base + 10, base + 10 * multiple
    if n % 2:
        return (f'Two bars show {a} and {b} orders. Their visible lengths are 10 and {b-base} units. '
                'Where does the axis start?',
                [base, 0, a],
                'Subtract the length of one bar from the value at its top.',
                f'The axis starts at {base}. Both {a} minus 10 and {b} minus {b-base} give {base}.')
    return (f'A chart shows {a} and {b} tickets sold. The bars start at {base}. '
            'How many times as long is the second bar as the first?',
            [multiple, multiple + 1, multiple - 1],
            'Subtract the starting line from each value before comparing the bars.',
            f'The visible lengths are {a} minus {base} and {b} minus {base}. '
            f'That gives 10 and {b-base}. The second bar looks {multiple} times as long.')


def _rates(n):
    size = 20 + 10 * (n // 2)
    a, b = (7, 4, 5)[n // 2 % 3] * size // 10, size
    if n % 2:
        return (f'At a workshop, {a} of {size} trainees finished in the morning and '
                f'{b} of {size*2} in the afternoon. Each finisher gets one badge. '
                'How many badges do you need in total?',
                [a+b, 3*size, b], 'Add the two groups of finishers.',
                f'Add {a} and {b} to get {a+b} badges. You need a count for this order.')
    pct = a * 100 // size
    answer = 'Monday' if pct > 50 else 'Tuesday' if pct < 50 else 'Same rate'
    days = ['Monday', 'Tuesday', 'Same rate']
    return (f'On Monday, {a} of {size} buses ran on time. On Tuesday, {b} of {2*size} did. '
            'Which day had the higher on-time rate?',
            [answer] + [day for day in days if day != answer],
            'Compare the share of buses that ran on time each day.',
            f'Monday had {a} of {size} on time, or {pct}%. Tuesday had {b} of {2*size}, or 50%.')


def _trend(n):
    start = 45 + n
    change = 3 + n % 9
    if n % 2:
        return (f'Monthly bike rentals went from {start} to {start-20} to {start-change}. '
                'How did the last month compare with the first?',
                [f'{change} fewer', f'{20-change} more', '20 fewer'],
                'Compare the first and last months, even if the line turns.',
                f'The last month had {change} fewer rentals, down from {start} to {start-change}. '
                'The final rise only made up part of the drop.')
    return (f'A library recorded {start}, {start+25} and {start+change} visits over three days. '
            'How did the last day compare with the first?',
            [f'{change} more', f'{25-change} fewer', '25 more'],
            'Start with the two days the question asks about.',
            f'Visits rose by {change} overall, from {start} to {start+change}. The final drop was {25-change}.')


QUESTIONS = {'baseline': _baseline, 'rates': _rates, 'trend': _trend}


def present(history, now):
    queue = schedule(history, now)
    if not queue or queue[0]['due'] > now:
        return None
    skill = queue[0]['skill']
    last = next((r for r in reversed(history) if r['skill'] == skill
                 and r['kind'] == 'revision' and r['when'] <= now), None)
    tag = last.get('tag', '') if last else ''
    n = (int(tag[1:]) + 1) % 100 if tag and tag.startswith('r') and tag[1:].isdigit() else 0
    prompt, choices, hint, _ = QUESTIONS[skill](n)
    # Rotate the alternatives independently of the order in which skills become due.
    offset = (n + 2 + tuple(QUESTIONS).index(skill)) % 3
    return dict(id=f'{skill}-{n}', skill=skill, prompt=prompt, hint=hint,
                choices=[str(c) for c in choices[offset:] + choices[:offset]])


def grade(task, answer):
    require(type(answer) is int and 0 <= answer < len(task['choices']))
    skill, index = task['id'].split('-')
    _, choices, _, feedback = QUESTIONS[skill](int(index))
    return dict(correct=task['choices'][answer] == str(choices[0]), feedback=feedback,
                tag=f'r{index}', skill=skill)
