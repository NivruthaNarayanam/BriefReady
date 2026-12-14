
import os
from dotenv import load_dotenv
import logging


# Load environment variables
load_dotenv()

from google import genai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from models import (
    BriefRequest,
    ProjectBrief,
    ScopeChangeRequest,
    ScopeChangeAnalysis,
    ScopeReviewRequest,
    ReviewedScopeReport,
    ClientResponseRequest,
    ClientResponseResult,
    AcceptanceCriteriaRequest,
AcceptanceCriteriaResult,
UpdatedBriefRequest,
UpdatedBriefResult,
)
from services.brief_generator import generate_project_brief
from services.scope_analyzer import analyze_scope_changes
from services.scope_review import build_reviewed_scope_report
from models import ScopeImpactRequest, ScopeImpactAnalysis

from services.scope_impact import (
    analyze_scope_impact as generate_scope_impact,
)
from services.client_response import (
    integrate_client_responses as process_client_responses,
)
from services.acceptance_criteria import (
    generate_acceptance_criteria as build_acceptance_criteria,
)

logger = logging.getLogger(__name__)
app = FastAPI(
    title="BriefReady API",
    description="AI-powered Project Requirement Clarification System",
    version="1.0.0"
)


# =========================================================
# CORS CONFIGURATION
# =========================================================

frontend_url = os.getenv("FRONTEND_URL")

allowed_origins = [
    "http://localhost:5173",
    "https://briefready-swart.vercel.app",
]

if frontend_url:
    frontend_url = frontend_url.rstrip("/")

    if frontend_url not in allowed_origins:
        allowed_origins.append(frontend_url)


app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,

    # Allow Vercel-generated deployment URLs
    allow_origin_regex=r"https://briefready-[a-z0-9]+-nivruthanarayanams-projects\.vercel\.app",

    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# ROOT ENDPOINT
# =========================================================

@app.get("/")
async def root():
    return {
        "message": "Welcome to BriefReady API!",
        "status": "Running"
    }


# =========================================================
# HEALTH CHECK
# =========================================================

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "BriefReady"
    }


# =========================================================
# GEMINI CONNECTION TEST
# =========================================================

@app.get("/test-gemini")
async def test_gemini():

    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="Gemini API key not found."
        )

    try:
        client = genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model=model,
            contents="Reply with exactly: BriefReady AI connection successful!"
        )

        return {
            "status": "success",
            "model": model,
            "response": response.text
        }

    except Exception as e:
        print("Gemini API error:", str(e))

        raise HTTPException(
            status_code=500,
            detail="Gemini API connection failed. Check backend terminal."
        )


# =========================================================
# GENERATE PROJECT BRIEF
# =========================================================

@app.post("/generate-brief", response_model=ProjectBrief)
def generate_brief(request: BriefRequest):

    try:
        brief = generate_project_brief(request.request_text)
        return brief

    except ValueError as error:
        print("BRIEF VALIDATION ERROR:", repr(error))

        raise HTTPException(
            status_code=422,
            detail={
                "error": "INVALID_AI_RESPONSE",
                "message": "The generated brief could not pass validation. Please try again."
            }
        )

    except RuntimeError as error:
        root_cause = error.__cause__

        print("BRIEF GENERATION ERROR:", repr(error))
        print("ROOT CAUSE:", repr(root_cause))

        raise HTTPException(
            status_code=503,
            detail={
                "error": "AI_SERVICE_UNAVAILABLE",
                "message": "Our AI service is temporarily unavailable.",
                "debug_error": str(root_cause) if root_cause else "Unknown error"
            }
        )

    except Exception as error:
        print("UNEXPECTED BRIEF ERROR:", repr(error))

        raise HTTPException(
            status_code=500,
            detail={
                "error": "INTERNAL_SERVER_ERROR",
                "message": "Something went wrong while generating your brief. Please try again."
            }
        )
@app.post(
    "/detect-scope-changes",
    response_model=ScopeChangeAnalysis
)
async def detect_scope_changes(
    request: ScopeChangeRequest
):
    """
    Compare an updated client request against
    the original project scope.
    """

    try:
        return analyze_scope_changes(request)

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )

    except Exception as error:
        logger.exception("Unexpected scope analysis error.")

        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred during scope analysis."
        )   
# =========================================================
# REVIEWED SCOPE REPORT
# =========================================================

@app.post(
    "/review-scope-changes",
    response_model=ReviewedScopeReport
)
async def review_scope_changes(
    request: ScopeReviewRequest
):
    """
    Apply user corrections and manual entries
    to the original AI scope analysis.
    """

    try:
        return build_reviewed_scope_report(request)

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except Exception:
        logger.exception(
            "Unexpected scope review error."
        )

        raise HTTPException(
            status_code=500,
            detail={
                "error": "SCOPE_REVIEW_FAILED",
                "message": (
                    "Unable to generate the reviewed scope report. "
                    "Please try again."
                )
            }
        )     
@app.post(
    "/analyze-scope-impact",
    response_model=ScopeImpactAnalysis
)
async def analyze_scope_impact_route(
    request: ScopeImpactRequest
):
    try:
        return generate_scope_impact(request)

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )

    except Exception:
        logger.exception(
            "Unexpected scope impact analysis error."
        )

        raise HTTPException(
            status_code=500,
            detail={
                "error": "SCOPE_IMPACT_ANALYSIS_FAILED",
                "message": (
                    "Unable to analyze scope impact. "
                    "Please try again."
                )
            }
        )  
@app.post(
    "/integrate-client-responses",
    response_model=ClientResponseResult
)
async def integrate_client_responses_route(
    request: ClientResponseRequest
):
    try:
        return process_client_responses(request)

    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error))

    except Exception:
        logger.exception(
            "Unexpected client response integration error."
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error": "CLIENT_RESPONSE_INTEGRATION_FAILED",
                "message": (
                    "Unable to integrate client responses. "
                    "Please try again."
                )
            }
        )   
@app.post(
    "/generate-acceptance-criteria",
    response_model=AcceptanceCriteriaResult
)
async def generate_acceptance_criteria_route(
    request: AcceptanceCriteriaRequest
):
    try:
        return build_acceptance_criteria(request)

    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    except RuntimeError as error:
        raise HTTPException(status_code=503, detail=str(error))

    except Exception:
        logger.exception(
            "Unexpected acceptance criteria generation error."
        )
        raise HTTPException(
            status_code=500,
            detail={
                "error": "ACCEPTANCE_CRITERIA_GENERATION_FAILED",
                "message": (
                    "Unable to generate acceptance criteria. "
                    "Please try again."
                )
            }
        )   
# =========================================================
# GENERATE UPDATED PROJECT BRIEF
# =========================================================

@app.post(
    "/generate-updated-brief",
    response_model=UpdatedBriefResult
)
async def generate_updated_brief_route(
    request: UpdatedBriefRequest
):
    try:
        print(
            "REVIEWED NOT ADDRESSED:",
            [
                item.original_requirement
                for item in request.reviewed_report.reviewed_not_addressed
            ]
        )

        # Generate a new brief using the updated client request.
        updated_brief = generate_project_brief(
            request.scope_request.updated_request
        )

        # Preserve original confirmed requirements that
        # were not addressed in the updated request.

        import re

        def normalize_requirement(text):
            return re.sub(
                r"[^\w₹]+",
                " ",
                str(text).lower()
            ).strip()

        existing_requirements = {
            normalize_requirement(item.text)
            for item in updated_brief.confirmed_requirements
        }

        original_requirements = {
            normalize_requirement(item.text): item
            for item in request.scope_request.original_brief.confirmed_requirements
        }

        for item in request.reviewed_report.reviewed_not_addressed:

            requirement_text = (
                item.original_requirement or ""
            ).strip()

            requirement_key = normalize_requirement(
                requirement_text
            )

            if (
                not requirement_key
                or requirement_key in existing_requirements
            ):
                continue

            original_requirement = original_requirements.get(
                requirement_key
            )

            if original_requirement:

                updated_brief.confirmed_requirements.append(
                    original_requirement.model_copy(deep=True)
                )

                existing_requirements.add(requirement_key)

        print(
            "FINAL CONFIRMED REQUIREMENTS:",
            [
                item.text
                for item in updated_brief.confirmed_requirements
            ]
        )

        return UpdatedBriefResult(
            original_brief=request.scope_request.original_brief,
            updated_brief=updated_brief,
            reviewed_scope_report=request.reviewed_report,
            scope_impact_analysis=request.impact_analysis,
        )

    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=503,
            detail=str(error)
        )

    except Exception:
        logger.exception(
            "Unexpected updated brief generation error."
        )

        raise HTTPException(
            status_code=500,
            detail={
                "error": "UPDATED_BRIEF_GENERATION_FAILED",
                "message": (
                    "Unable to generate the updated project brief. "
                    "Please try again."
                )
            }
        )