from models import (
    ScopeReviewRequest,
    ReviewedScopeReport,
    ScopeChangeItem,
)


# =========================================================
# CATEGORY MAPPING
# =========================================================

CATEGORY_FIELDS = {
    "added": "reviewed_added",
    "modified": "reviewed_modified",
    "explicitly_removed": "reviewed_explicitly_removed",
    "unchanged": "reviewed_unchanged",
    "not_addressed": "reviewed_not_addressed",
}

AI_CATEGORY_FIELDS = {
    "added": "added",
    "modified": "modified",
    "explicitly_removed": "explicitly_removed",
    "unchanged": "unchanged",
    "not_addressed": "not_addressed",
}


# =========================================================
# BUILD REVIEWED SCOPE REPORT
# =========================================================

def build_reviewed_scope_report(
    review_request: ScopeReviewRequest,
) -> ReviewedScopeReport:
    """
    Build a reviewed scope report by applying user corrections
    and manual changes to the original AI findings.

    The original AI analysis is preserved unchanged.
    """

    ai_analysis = review_request.ai_analysis

    reviewed = {
        category: []
        for category in CATEGORY_FIELDS
    }

    rejected_findings = []

    # -----------------------------------------------------
    # VALIDATE CORRECTION REFERENCES
    # -----------------------------------------------------

    valid_keys = set()

    for category, field in AI_CATEGORY_FIELDS.items():

        items = getattr(ai_analysis, field)

        for index in range(len(items)):
            valid_keys.add(f"{category}-{index}")

    unknown_keys = (
        set(review_request.corrections.keys())
        - valid_keys
    )

    if unknown_keys:
        raise ValueError(
            "One or more corrections refer to invalid AI findings."
        )

    # -----------------------------------------------------
    # APPLY USER CORRECTIONS
    # -----------------------------------------------------

    for original_category, field in AI_CATEGORY_FIELDS.items():

        items = getattr(ai_analysis, field)

        for index, item in enumerate(items):

            correction_key = (
                f"{original_category}-{index}"
            )

            correction = review_request.corrections.get(
                correction_key
            )

            # Preserve the original AI finding.
            reviewed_item = item.model_copy(deep=True)

            if correction and correction.incorrect:

                rejected_findings.append(
                    reviewed_item
                )

                continue

            final_category = original_category

            if correction and correction.category:
                final_category = correction.category

            reviewed[final_category].append(
                reviewed_item
            )

    # -----------------------------------------------------
    # ADD MANUAL SCOPE CHANGES
    # -----------------------------------------------------

    for manual_change in review_request.manual_changes:

        manual_item = ScopeChangeItem(
            original_requirement=(
                manual_change.original_requirement or None
            ),
            updated_requirement=(
                manual_change.updated_requirement
            ),
            original_evidence=[],
            updated_evidence=[],
            explanation=(
                manual_change.explanation
                + " (Manually added by the user.)"
            ),
        )

        reviewed[manual_change.category].append(
            manual_item
        )

    # -----------------------------------------------------
    # BUILD FINAL REPORT
    # -----------------------------------------------------

    return ReviewedScopeReport(
        original_ai_analysis=ai_analysis.model_copy(
            deep=True
        ),
        reviewed_added=reviewed["added"],
        reviewed_modified=reviewed["modified"],
        reviewed_explicitly_removed=(
            reviewed["explicitly_removed"]
        ),
        reviewed_unchanged=reviewed["unchanged"],
        reviewed_not_addressed=reviewed["not_addressed"],
        rejected_findings=rejected_findings,
       
    )