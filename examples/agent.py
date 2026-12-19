"""A minimal custom text controller for the PermitTrace adapter interface."""


def create():
    from permittrace.agents import reference_action

    def decide(view):
        # Replace this call with your own policy. The scorer's labels, application
        # state and full ledger are intentionally absent from the actor's view.
        return reference_action(view)

    return decide
