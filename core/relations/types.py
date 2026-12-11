"""Memory relation taxonomy shared by the classifier and lifecycle."""

RELATION_TYPES: tuple[str, ...] = (
    "SUPERSEDES",
    "CONTRADICTS",
    "REFINES",
    "DUPLICATES",
    "SUPPORTS",
    "TEMPORAL_VARIANT",
    "EXCEPTION",
    "UNRELATED",
)

#: Relations that keep both memories but record an edge.
LINK_RELATIONS = frozenset(
    {
        "CONTRADICTS",
        "REFINES",
        "SUPPORTS",
        "TEMPORAL_VARIANT",
        "EXCEPTION",
    }
)

#: Relations that change the lifecycle of the old memory.
DEPRECATE_RELATION = "SUPERSEDES"
MERGE_RELATION = "DUPLICATES"
