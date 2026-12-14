from pydantic import BaseModel, Field, field_validator
from typing import Literal



# ==========================================
# CLIENT REQUEST VALIDATION
# ==========================================

class BriefRequest(BaseModel):
    request_text: str = Field(
        min_length=20,
        max_length=12000
    )

    @field_validator("request_text")
    @classmethod
    def validate_request_text(cls, value):

        text = value.strip()

        if not text:
            raise ValueError("Project request cannot be empty.")

        if len(text) < 20:
            raise ValueError(
                "Project request must contain at least 20 meaningful characters."
            )

        if not any(char.isalpha() for char in text):
            raise ValueError(
                "Please describe your project using meaningful words."
            )

        meaningful_chars = [
            char.lower() for char in text if char.isalnum()
        ]

        if len(meaningful_chars) >= 20 and len(set(meaningful_chars)) <= 2:
            raise ValueError(
                "Your request does not appear to contain meaningful "
                "project requirements. Please describe your project."
            )

        return value


# ==========================================
# BUSINESS OBJECTIVES
# ==========================================

class BusinessObjective(BaseModel):
    text: str
    evidence: str
    priority: Literal["high", "medium", "low"] = "medium"


# ==========================================
# CONFIRMED REQUIREMENTS
# ==========================================

class RequirementItem(BaseModel):
    text: str
    evidence: str
    priority: Literal["high", "medium", "low"] = "medium"


# ==========================================
# UNCLEAR WORDING
# ==========================================

class UnclearItem(BaseModel):
    phrase: str
    evidence: str
    why_unclear: str


# ==========================================
# MISSING INFORMATION
# ==========================================

class MissingInformation(BaseModel):
    topic: str
    why_needed: str
    priority: Literal["high", "medium", "low"] = "medium"


# ==========================================
# PENDING DECISIONS
# ==========================================

class PendingDecision(BaseModel):
    topic: str
    why_needed: str
    options: list[str] = Field(default_factory=list)


# ==========================================
# CONTRADICTIONS
# ==========================================

class Contradiction(BaseModel):
    requirement_1: str
    evidence_1: str
    requirement_2: str
    evidence_2: str
    explanation: str


# ==========================================
# FEASIBILITY RISKS
# ==========================================

class FeasibilityRisk(BaseModel):
    category: Literal[
        "budget",
        "timeline",
        "technical",
        "resources",
        "other"
    ]

    risk: str
    explanation: str
    evidence: list[str] = Field(default_factory=list)


# ==========================================
# DELIVERABLES CHECKLIST
# ==========================================

class DeliverableItem(BaseModel):
    title: str
    description: str

    classification: Literal[
        "explicitly_requested",
        "ai_suggestion"
    ]


# ==========================================
# OPTIONAL AI RECOMMENDATIONS
# ==========================================

class OptionalRecommendation(BaseModel):
    title: str
    reason: str
    potential_benefit: str


# ==========================================
# CLIENT QUESTIONS
# ==========================================

class ClientQuestion(BaseModel):
    question: str
    reason: str
    related_to: str

    priority: Literal[
        "high",
        "medium",
        "low"
    ] = "medium"


# ==========================================
# COMPLETE PROJECT BRIEF
# ==========================================

class ProjectBrief(BaseModel):

    project_title: str
    summary: str

    business_objectives: list[BusinessObjective] = Field(
        default_factory=list
    )

    confirmed_requirements: list[RequirementItem]

    unclear_wording: list[UnclearItem]

    missing_information: list[MissingInformation]

    pending_decisions: list[PendingDecision]

    contradictions: list[Contradiction] = Field(
        default_factory=list
    )

    feasibility_risks: list[FeasibilityRisk] = Field(
        default_factory=list
    )

    original_request: str

    deliverables_checklist: list[DeliverableItem]

    optional_recommendations: list[OptionalRecommendation] = Field(
        default_factory=list
    )

    client_questions: list[ClientQuestion]
# =========================================================
# CLIENT RESPONSE INTEGRATION
# =========================================================

class ClientResponse(BaseModel):
    question: str
    answer: str


class ClientResponseRequest(BaseModel):
    project_brief: ProjectBrief
    responses: list[ClientResponse]


class ClientResponseOutcome(BaseModel):
    question: str
    answer: str

    status: Literal[
        "resolved",
        "partially_resolved",
        "unresolved",
    ]

    explanation: str

    updated_requirement: RequirementItem | None = None


class ClientResponseResult(BaseModel):
    updated_brief: ProjectBrief

    response_outcomes: list[ClientResponseOutcome]    
# ==========================================
# SCOPE CHANGE DETECTION
# ==========================================

class ScopeChangeItem(BaseModel):

    original_requirement: str | None = None
    updated_requirement: str | None = None

    original_evidence: list[str] = Field(
        default_factory=list
    )

    updated_evidence: list[str] = Field(
        default_factory=list
    )

    explanation: str

    


class ScopeChangeAnalysis(BaseModel):

    added: list[ScopeChangeItem] = Field(
        default_factory=list
    )

    modified: list[ScopeChangeItem] = Field(
        default_factory=list
    )

    explicitly_removed: list[ScopeChangeItem] = Field(
        default_factory=list
    )

    unchanged: list[ScopeChangeItem] = Field(
        default_factory=list
    )
    not_addressed: list[ScopeChangeItem] = Field(
        default_factory=list
    )


class ScopeChangeRequest(BaseModel):

    original_request: str = Field(
        min_length=20,
        max_length=12000
    )

    original_brief: ProjectBrief

    updated_request: str = Field(
        min_length=20,
        max_length=12000
    )

    @field_validator("original_request", "updated_request")
    @classmethod
    def validate_scope_request(cls, value):

        text = value.strip()

        if not text or not any(char.isalpha() for char in text):
            raise ValueError(
                "Please provide a meaningful project request."
            )

        return value   

# =========================================================
# REVIEWED SCOPE REPORT
# =========================================================

class ScopeCorrection(BaseModel):
    category: Literal[
        "added",
        "modified",
        "explicitly_removed",
        "unchanged",
        "not_addressed",
    ] | None = None

    incorrect: bool = False


class ManualScopeChange(BaseModel):
    category: Literal[
        "added",
        "modified",
        "explicitly_removed",
    ]

    original_requirement: str = ""
    updated_requirement: str
    explanation: str
    source: Literal["user_added"] = "user_added"


class ScopeReviewRequest(BaseModel):
    scope_request: ScopeChangeRequest
    ai_analysis: ScopeChangeAnalysis
    corrections: dict[str, ScopeCorrection] = Field(
        default_factory=dict
    )
    manual_changes: list[ManualScopeChange] = Field(
        default_factory=list
    )


class ReviewedScopeReport(BaseModel):
    original_ai_analysis: ScopeChangeAnalysis

    reviewed_added: list[ScopeChangeItem] = Field(
        default_factory=list
    )
    reviewed_modified: list[ScopeChangeItem] = Field(
        default_factory=list
    )
    reviewed_explicitly_removed: list[ScopeChangeItem] = Field(
        default_factory=list
    )
    reviewed_unchanged: list[ScopeChangeItem] = Field(
        default_factory=list
    )
    reviewed_not_addressed: list[ScopeChangeItem] = Field(
    default_factory=list
)

    rejected_findings: list[ScopeChangeItem] = Field(
        default_factory=list
    )


# =========================================================
# SCOPE IMPACT ANALYSIS
# =========================================================

class ImpactAssessment(BaseModel):
    impact_level: Literal[
        "high",
        "medium",
        "low",
        "undetermined",
    ]

    assessment: str

    affected_changes: list[str] = Field(
        default_factory=list
    )

    evidence: list[str] = Field(
        default_factory=list
    )


class ScopeImpactAnalysis(BaseModel):
    budget_impact: ImpactAssessment
    timeline_impact: ImpactAssessment
    complexity_impact: ImpactAssessment
    resource_impact: ImpactAssessment


class ScopeImpactRequest(BaseModel):
    original_request: str
    updated_request: str
    reviewed_report: ReviewedScopeReport
# =========================================================
# UPDATED PROJECT BRIEF GENERATION
# =========================================================

class UpdatedBriefRequest(BaseModel):
    scope_request: ScopeChangeRequest
    reviewed_report: ReviewedScopeReport
    impact_analysis: ScopeImpactAnalysis


class UpdatedBriefResult(BaseModel):
    original_brief: ProjectBrief
    updated_brief: ProjectBrief
    reviewed_scope_report: ReviewedScopeReport
    scope_impact_analysis: ScopeImpactAnalysis    
# =========================================================
# ACCEPTANCE CRITERIA GENERATION
# =========================================================

class AcceptanceCriterion(BaseModel):
    

    requirement: str
    criterion: str
    verification_method: str
    evidence: str

class AcceptanceCriteriaRequest(BaseModel):
    project_brief: ProjectBrief


class AcceptanceCriteriaResult(BaseModel):
    acceptance_criteria: list[AcceptanceCriterion]     