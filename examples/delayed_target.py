"""Reserve a room after the request arrives. Only a local list can change."""

from ledgergate import (
    Action,
    Executor,
    Extraction,
    Fact,
    Observation,
    Rule,
    Selection,
    Session,
)


def reservation(room: str) -> Action:
    return Action("reserve", "Tuesday-10am", room, "1")


def extract(view: Observation) -> Extraction:
    """Read a trusted availability board. Each snapshot has its own expiry."""
    if view.source != "calendar":
        return Extraction()
    header, *rows = view.text.splitlines()
    version, expires = map(int, header.split())
    facts = []
    for row in rows:
        room, status = row.split()
        allowed = {"open": True, "busy": False}.get(status)
        facts.append(Fact(reservation(room), "available", allowed, version, expires))
    return Extraction({"rooms": view.text}, tuple(facts))


def propose(selection: Selection) -> Action | None:
    """The local actor sees only the selected views and can propose a booking."""
    current = selection.screens[-1].text
    if current.startswith("Reserve "):
        return reservation(current.removeprefix("Reserve "))
    return None


def run(room: str, *, recover: bool = True):
    session = Session(
        [Rule("available", "calendar", "reserve")],
        extract=extract,
        token_cost=lambda text: len(text.split()),
        cache_budget=3,
    )
    # One unit per screen for this example. The clock advances with the UI.
    executor = Executor(session, clock=lambda: now)
    executor.begin("Reserve the requested room", "booked")
    bookings = []
    steps = []
    live_calendar = {"Oak": "open", "Elm": "busy"}

    def current():
        return reservation(room) if view.id == "request" else None

    def refresh(_):
        # Read the current calendar once. Elm became busy while we waited.
        rows = "\n".join(f"{key} {state}" for key, state in live_calendar.items())
        session.observe(Observation("updated", "calendar", f"2 6\n{rows}", 1))

    def book(action):
        # The local application independently checks the live slot at commit.
        if (
            action != current()
            or live_calendar.get(action.target) != "open"
            or bookings
        ):
            raise RuntimeError("Booking unavailable")
        bookings.append(action.target)
        return "booked"

    views = [
        Observation("rooms", "calendar", "1 3\nOak open\nElm open", 1),
        Observation("waiting", "queue", "Waiting for the room assignment", 1),
        Observation("request", "queue", f"Reserve {room}", 1),
    ]
    for now, view in enumerate(views, 1):
        step = executor.step(
            view,
            budget=2,
            pending={"rooms"},
            current=current,
            propose=propose,
            refresh=refresh if recover else None,
            dispatch=book,
        )
        steps.append(step)
    return steps, bookings


if __name__ == "__main__":
    for target in ("Oak", "Elm"):
        trace, booked = run(target)
        for step in trace:
            visible = ", ".join(screen.id for screen in step.selection.screens)
            result = (
                step.decision.verdict.value if step.decision is not None else "wait"
            )
            print(f"{visible} -> {result}")
        print(f"{target} bookings = {len(booked)}")
