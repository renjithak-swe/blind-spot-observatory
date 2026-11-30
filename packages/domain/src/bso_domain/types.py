from enum import StrEnum


class EpistemicCharacter(StrEnum):
    """
    How a piece of knowledge was produced.
    Independent of review status — a REVIEWED claim may still be SPECULATIVE.
    """
    EMPIRICAL = "EMPIRICAL"
    INFERRED = "INFERRED"
    SITUATED = "SITUATED"
    SPECULATIVE = "SPECULATIVE"


class ReviewStatus(StrEnum):
    NOT_REVIEWED = "NOT_REVIEWED"
    UNDER_REVIEW = "UNDER_REVIEW"
    REVIEWED = "REVIEWED"
    DISPUTED = "DISPUTED"
    WITHDRAWN = "WITHDRAWN"
