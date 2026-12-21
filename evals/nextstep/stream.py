"""Replay only learner, activity and clock from the pinned public release."""
import hashlib
import itertools
import random
from pathlib import Path
from collections import defaultdict
from learning.sequence import Sequence

CACHE = Path('.local/nextstep')
SOURCE = CACHE / 'mooc.csv'
SHA = '5e29679063c6e416c2ae741d94a8f2b8e996f21e7cbf278488687fb6cb1df15a'
TRAIN, TEST, END = 329400, 370574, 411749
ITEMS = list(range(97))
random.Random(20261221).shuffle(ITEMS)


def read(stop):
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SHA:
        raise ValueError('Unexpected JODIE MOOC file')
    with SOURCE.open() as src:
        next(src)
        for n, line in enumerate(itertools.islice(src, stop)):
            user, item, time, _ = line.split(',', 3)
            yield n, int(user), int(item), int(float(time))


def replay(events, selected, after=None, boundary=None):
    model = Sequence()
    histories = defaultdict(list)
    times = defaultdict(list)
    for clock, group in itertools.groupby(events, key=lambda e: e[3]):
        batch = list(group)
        if after and batch[0][0] == boundary:
            after(None, [], model)
            for user, history in histories.items():
                after(user, history, model)
        for n, user, item, _ in batch:
            if selected(n):
                yield n, user, item, clock, histories[user], times[user], model
        for _, user, item, _ in batch:
            model.observe(histories[user], item)
            histories[user].append(item)
            times[user].append(clock)
        if after and batch[0][0] >= boundary:
            for user in dict.fromkeys(e[1] for e in batch):
                after(user, histories[user], model)
