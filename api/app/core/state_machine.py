from app.models.enums import LeadState

# Table-driven even with only two states, per the brief — adding a state
# later means adding an entry here, not branching logic.
ALLOWED_TRANSITIONS: dict[LeadState, set[LeadState]] = {
    LeadState.PENDING: {LeadState.REACHED_OUT},
    LeadState.REACHED_OUT: set(),
}


def allowed_targets(current: LeadState) -> set[LeadState]:
    return ALLOWED_TRANSITIONS.get(current, set())


def is_allowed_transition(current: LeadState, target: LeadState) -> bool:
    return target in allowed_targets(current)
