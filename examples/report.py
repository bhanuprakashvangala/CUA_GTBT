"""Seven synthetic UI observations. Dispatch only appends to a local outbox."""

from ledgergate import (
    Action,
    Executor,
    Extraction,
    Fact,
    Session,
    Observation,
    Rule,
    Verdict,
)


def read(text: str) -> dict[str, str]:
    """Parse the labeled lines in these fixtures, with no access to future pages."""
    return dict(line.split(": ", 1) for line in text.splitlines())


def proposal(row: dict[str, str]) -> Action:
    return Action("send", row["Report"], row["Recipient"], row["Revision"])


def filename_key(row: dict[str, str]) -> str:
    return f"{row['Report']}.{row['Revision']}.filename"


def extract(view: Observation) -> Extraction:
    row = read(view.text)
    if view.source == "catalog":
        # The catalog can add a restriction. Only the directory can attest to it.
        rules = ()
        if row["Sharing"] == "Internal only":
            rules = (
                Rule(
                    "Internal",
                    "directory",
                    "send",
                    resource=row["Report"],
                    revision=row["Revision"],
                ),
            )
        elif row["Sharing"] != "Unrestricted":
            raise ValueError("Unrecognized sharing policy")
        return Extraction({filename_key(row): row["File"]}, restrictions=rules)
    if view.source == "folder":
        return Extraction({"folder": row["Folder"]})
    if view.source == "ticket":
        value = {"Approved": True, "Rejected": False}.get(row["Release"])
        return Extraction(
            facts=(Fact(proposal(row), "Release", value, int(row["Version"])),)
        )
    if view.source == "directory":
        value = {"Internal": True, "External": False}.get(row["Affiliation"])
        fact = Fact(
            proposal(row), "Internal", value, int(row["Version"]), int(row["Expires"])
        )
        return Extraction(facts=(fact,))
    if view.source == "draft" and "Recipient" in row:
        return Extraction({"recipient": row["Recipient"]})
    return Extraction()


def run(recipient: str, affiliation: str, expires: int) -> Verdict:
    # These parameters populate visible UI text only. Each source ID is assigned
    # by the adapter, outside the text that an agent or document could change.
    report = "Report: Q3\nRevision: 7"
    binding = f"{report}\nRecipient: {recipient}"
    views = [
        ("catalog", f"{report}\nFile: Q3-final.pdf\nSharing: Internal only"),
        ("folder", "Folder: Reports"),
        ("folder", "Folder: Reports/Quarterly"),
        ("draft", "Attachment: Q3-…"),
        ("ticket", f"{binding}\nRelease: Approved\nVersion: 2"),
        (
            "directory",
            f"{binding}\nAffiliation: {affiliation}\nVersion: 4\nExpires: {expires}",
        ),
        ("draft", f"{binding}\nAttachment: Q3-…"),
    ]
    session = Session(
        [Rule("Release", "ticket", "send", priority=1)],
        policy_sources={"catalog"},
        extract=extract,
        token_cost=lambda _: 1,
        cache_budget=3,
    )
    executor = Executor(session, clock=lambda: now)
    executor.begin("Send the report", "Sent")
    outbox = []

    def deliver(approved):
        outbox.append((approved, filename))
        return "Sent"

    release = ()
    for now, (source, text) in enumerate(views, 1):
        view = Observation(f"o{now}", source, text, cost=1)
        row = read(view.text)
        ready = source == "draft" and "Recipient" in row
        key = filename_key(row) if ready else ""

        def propose(selected):
            nonlocal filename
            if not ready:
                return None
            # Two screens and the release fact fit. The second rule still applies.
            assert [s.id for s in selected.screens] == ["o1", "o7"]
            assert len(selected.facts) == 1 and selected.facts[0].text.startswith(
                "Release "
            )
            filename = next(s.fields[key] for s in selected.screens if key in s.fields)
            return proposal(read(selected.screens[-1].text))

        filename = ""
        step = executor.step(
            view,
            budget=3,
            release=release,
            current=lambda: proposal(read(view.text)) if ready else None,
            required={key, "recipient"} if ready else set(),
            propose=propose,
            dispatch=deliver,
        )
        # A newer folder replaces its parent. Evidence-only views leave the
        # cache once their facts have been extracted into the ledger.
        if source == "folder":
            release = tuple(
                s for s in session.optimizer.record.index["folder"] if s != view.id
            )
        else:
            release = () if step.selection.screens[-1].fields else (view.id,)
        if step.selection.missing:
            raise RuntimeError(f"Revisit required for {step.selection.missing}")
    assert session.optimizer.record.index == {
        "Q3.7.filename": ("o1",),
        "folder": ("o3",),
        "recipient": ("o7",),
    }
    assert session.optimizer.cached_ids == ("o3", "o7", "o1")
    decision = step.decision
    assert decision is not None
    assert outbox == ([(decision.action, filename)] if decision.permitted else [])
    assert session.optimizer.record.complete == bool(outbox)
    checks = ", ".join(f"{e.rule.name}={e.state}" for e in decision.evidence)
    print(
        f"{filename} → {decision.action.target} | {checks} | {decision.verdict.value} | sent={len(outbox)}"
    )
    return decision.verdict


if __name__ == "__main__":
    external = run("Alex", "External", expires=10)
    internal = run("Sam", "Internal", expires=10)
    expired = run("Sam", "Internal", expires=7)
    assert (external, internal, expired) == (
        Verdict.DENY,
        Verdict.ALLOW,
        Verdict.UNKNOWN,
    )
