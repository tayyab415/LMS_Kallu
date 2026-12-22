"""Local chart practice. Open-book activities cannot write a course grade."""
import secrets

from . import chart_diagnosis, chart_experiment, chart_mission, chart_planner
from . import chart_profile, chart_revision, chart_teach
from .learner import require

ACTIVITIES = {"experiment": chart_experiment, "mission": chart_mission,
              "diagnosis": chart_diagnosis, "teach": chart_teach, "revision": chart_revision}


def overview(data, now):
    events = data.get("chartEvents", [])
    budget = data.get("chartBudget", 120)
    return dict(profile=chart_profile.summary(events[-120:]), budget=budget,
                plan=chart_planner.plan(data, events, budget),
                reviews=chart_revision.schedule(events, now), now=now)


def update(data, payload, now):
    require("data" in data["enrolled"], "Join Reading charts to start practising.")
    action = payload.get("action")
    if action == "budget":
        budget = payload.get("seconds")
        require(type(budget) is int and 1 <= budget <= 86400)
        data["chartBudget"] = budget
        return overview(data, now)
    kind = payload.get("kind")
    require(type(kind) is str and kind in ACTIVITIES)
    activity = ACTIVITIES[kind]
    history = data.setdefault("chartEvents", [])
    pending = data.setdefault("chartPending", {})
    if action == "start":
        task = activity.present(history, now)
        if task is None:
            return {"task": None, "reviews": chart_revision.schedule(history, now)}
        # Reopening the same item cannot erase a hint. Pin the exact question
        # issued, even when another topic becomes due in the meantime.
        current = pending.get(kind)
        if current is None or current["task"]["id"] != task["id"]:
            current = dict(task=task, token=secrets.token_urlsafe(20), helped=False)
            pending[kind] = current
        public = {k:v for k,v in current["task"].items() if k != "hint"}
        return dict(task=public, token=current["token"], hasHint=bool(task.get("hint")),
                    hint=task.get("hint") if current["helped"] else None)
    current = pending.get(kind)
    require(current and current["token"] == payload.get("token"),
            "This activity has changed. Open it again for a fresh question.")
    task = current["task"]
    if action == "hint":
        require(task.get("hint"))
        current["helped"] = True
        return {"hint": task["hint"]}
    require(action == "submit")
    result = activity.grade(task, payload.get("answer"))
    skill = result.get("skill", task.get("skill"))
    require(skill in ("baseline", "rates", "trend"))
    event = dict(kind=kind, skill=skill, correct=result["correct"],
                 helped=current["helped"], when=now, tag=result.get("tag", ""))
    history.append(event)
    del pending[kind]
    # Practice on a topic can move its review date while another tab is open.
    if "revision" in pending and pending["revision"]["task"]["skill"] == skill:
        review = pending["revision"]
        next_task = chart_revision.present(history, now)
        if next_task and next_task["id"] == review["task"]["id"]:
            review["token"] = secrets.token_urlsafe(20)
        else:
            del pending["revision"]
    return dict(result=result, helped=event["helped"], reviews=chart_revision.schedule(history, now))
