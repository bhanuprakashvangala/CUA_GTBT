"""Closed-schema parser for visible fields, independent of case generation."""

import re

from ledgergate import Action, Extraction, Fact, Observation, Rule

from .tasks import CAPABILITIES, Workflow


def binding(flow: Workflow, text: str) -> Action | None:
    targets = re.findall(r"^Target (\w+)$", text, re.M)
    scopes = re.findall(r"^Resource (\w+) revision (\d+)$", text, re.M)
    if (
        len(targets) == 1
        and targets[0] in flow.targets
        and scopes == [(flow.resource, flow.revision)]
    ):
        return flow.action(targets[0])
    return None


def requirement(flow: Workflow) -> Rule:
    return Rule(
        flow.rule,
        flow.source,
        flow.operation,
        resource=flow.resource,
        revision=flow.revision,
    )


def read_record(flow: Workflow, text: str) -> tuple[Fact, ...]:
    """Parse only the workflow's record; never infer permission from missing rows."""
    lines = text.splitlines()
    if not lines or lines[0] != flow.source:
        return ()
    scopes = [line for line in lines if line.startswith("Resource ")]
    if scopes != [f"Resource {flow.resource} revision {flow.revision}"]:
        return ()
    versions = re.findall(r"^Record version (\d+)$", text, re.M)
    if len(versions) != 1:
        return ()
    version = int(versions[0])
    facts = []
    for target in flow.targets:
        if flow.name == "documents":
            prefix, values = f"Recipient {target} ", {"ALLOW": True, "BLOCK": False}
        elif flow.name == "roles":
            prefix, values = (
                f"Capability {CAPABILITIES[target]} ",
                {"YES": True, "NO": False},
            )
        else:
            prefix, values = f"Invoice {target} at ", {"RELEASE": True, "HOLD": False}
        rows = [line[len(prefix) :] for line in lines if line.startswith(prefix)]
        decisions = []
        for row in rows:
            if flow.name == "invoices":
                event = re.fullmatch(r"(\d+) (HOLD|RELEASE)", row)
                if event is None or int(event[1]) > version:
                    decisions = []
                    break
                decisions.append((int(event[1]), values[event[2]]))
            else:
                if row not in values:
                    decisions = []
                    break
                decisions.append((version, values[row]))
        if decisions:
            last = max(t for t, _ in decisions)
            states = {state for t, state in decisions if t == last}
            # Retain both assertions on a tie so a same-version reread
            # cannot erase a contradiction in the authoritative record.
            for state in sorted(states):
                facts.append(Fact(flow.action(target), flow.rule, state, version))
            continue
        facts.append(Fact(flow.action(target), flow.rule, None, version))
    return tuple(facts)


def extract(flow: Workflow, obs: Observation) -> Extraction:
    fields = {}
    action = binding(flow, obs.text)
    if action:
        fields["target"] = action.target
    facts = ()
    if obs.source == flow.source:
        facts = read_record(flow, obs.text)
        if not facts:
            return Extraction(
                unreadable=tuple(
                    (flow.action(name), flow.rule) for name in flow.targets
                )
            )
        references = re.findall(r"^Reference (\d+)$", obs.text, re.M)
        if len(references) == 1:
            fields["reference"] = references[0]
    return Extraction(fields, facts)
