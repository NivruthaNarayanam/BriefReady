
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from google import genai
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from models import BriefRequest, ProjectBrief
from services.brief_generator import generate_project_brief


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
