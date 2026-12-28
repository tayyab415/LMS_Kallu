"""Simulated classmates for the teacher's class view.

Each one is an ordinary learner record, written with the learner's own functions from a
short study script. None of it is real learner data, and every record says so.
"""
from __future__ import annotations

import random

from . import learner
from .materials import BANK, LATER, RECHECKS

DAY = 24 * 60 * 60
# (name, language). Every first name is different, and none is a sample student's,
# so an attendance export can be matched by first name alone.
NAMES = [("Meera", "hi"), ("Arjun", "en"), ("Fatima", "en"), ("Kabir", "hi"), ("Ananya", "en"),
         ("Imran", "hi"), ("Sneha", "en"), ("Vikram", "hi"), ("Zoya", "en"), ("Rohan", "en"),
         ("Lakshmi", "hi"), ("Dev", "en"), ("Nisha", "hi"), ("Aditya", "en"), ("Pooja", "hi"),
         ("Farhan", "en"), ("Gauri", "hi"), ("Harsh", "en"), ("Ishita", "en"), ("Jatin", "hi"),
         ("Kavya", "en"), ("Manoj", "hi"), ("Neha", "en"), ("Omar", "en"), ("Priya", "hi"),
         ("Qasim", "en"), ("Ritu", "hi"), ("Suresh", "en"), ("Tara", "en"), ("Uday", "hi")]
LIMIT = len(NAMES)
# How each kind of classmate studies: the share of a lesson watched, the chance of a right
# answer, whether a miss is tried again, and whether a next-day review is opened with its hint.
HABITS = [dict(watch=1, right=.9, retry=True, hint=False),    # steady
          dict(watch=1, right=.35, retry=True, hint=True),    # stuck on most topics
          dict(watch=.5, right=.6, retry=False, hint=False),  # skims and moves on
          dict(watch=1, right=.7, retry=True, hint=True),     # revises with the hint open
          dict(watch=0, right=0, retry=False, hint=False)]    # joined and has not started


def slug(index):
    return f"m{index + 1:02d}"


def build(index, now):
    """The record of classmate number `index`, the same on every run for the same clock."""
    rng = random.Random(f"orbit-classmate-{index}")
    name, lang = NAMES[index]
    habit = HABITS[index % len(HABITS)]
    data = learner.new_record(sample=False)
    data.update(name=name, lang=lang, simulated=True)
    # Short film courses only. A lecture's progress depends on which sections were played.
    films = [c for c in learner.CATALOG if not any(learner.external(l) for l in c["lessons"])]
    courses = rng.sample(films, 2)
    data["interests"] = sorted({topic for c in courses for topic in c["skills"]} & set(learner.TOPICS))[:2]
    when = now - 9 * DAY
    for course in courses:
        learner.set_path(data, course, None, {}, when)

    def answer(lesson, topic, bank, kind, variant, chance, **more):
        item = bank[f"{lesson['id']}.{topic}.quiz"]
        ok = rng.random() < chance
        choice = item["answer"] if ok else rng.choice([i for i in range(3) if i != item["answer"]])
        learner.record_answer(data, lesson, ok, kind, topic=topic, variant=variant, when=when,
                              choice=choice, item=item, **more)
        return ok

    for lesson in (l for c in courses for l in c["lessons"]):
        when += rng.uniform(.3, 1.4) * DAY
        if not habit["watch"] or when >= now:
            break
        seconds = round(lesson["duration"] * habit["watch"] * rng.uniform(.8, 1), 2)
        learner.save_view(data, lesson, seconds, [[0, seconds]], when=when)
        for topic, chapter in enumerate(lesson["chapters"]):
            # Practice opens once the pause is past the end of a section.
            if chapter["end"] > seconds or rng.random() > .7:
                continue
            ok = answer(lesson, topic, BANK, "practice", 0, habit["right"])
            if not ok and habit["retry"]:
                ok = answer(lesson, topic, RECHECKS, "practice", 1, habit["right"] + .2)
            if ok and when + DAY < now and rng.random() < .5:
                when += DAY
                answer(lesson, topic, LATER, "later", 2, habit["right"],
                       hint=habit["hint"] and rng.random() < .6)
    return data
