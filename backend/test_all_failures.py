from services import brief_generator as bg

def fail_gemini(model, contents):
    raise RuntimeError("Simulated Gemini failure")

def fail_groq(prompt):
    raise RuntimeError("Simulated Groq failure")

bg.generate_with_retries = fail_gemini
bg.generate_with_groq = fail_groq

request = "I need a website for my photography business with a gallery and contact information."

try:
    bg.generate_project_brief(request)
    print("ERROR: Expected failure did not occur")
except RuntimeError as error:
    print("ALL PROVIDERS FAILURE TEST PASSED")
    print("Handled error:", error)
