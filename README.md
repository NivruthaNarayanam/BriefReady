BriefReady – AI-Powered Project Requirement Analysis

BriefReady is an AI-powered web application that transforms vague and unstructured project requests into clear, structured, and actionable project briefs.

It helps freelancers, developers, startup teams, and project managers identify confirmed requirements, detect ambiguity, highlight missing information, identify contradictions, and generate clarification questions before project development begins.

The application also supports ongoing requirement management through scope change detection, client response integration, and acceptance criteria generation.

Live Application

Application: https://briefready-swart.vercel.app/

Backend API Documentation: https://briefreadybackend.vercel.app/docs

GitHub Repository: https://github.com/NivruthaNarayanam/BriefReady

Features

Project Request Submission – Allows users to submit project descriptions in natural language.

AI-Based Requirement Analysis – Analyses project requests to identify important requirements and expectations.

Requirement Classification – Categorizes requirements based on their clarity and completeness.

Evidence Extraction and Verification – Extracts supporting evidence from the original request and validates it.

Ambiguity Detection – Identifies unclear wording and expectations.

Contradiction Detection – Detects conflicting instructions within project requests.

Structured Project Brief Generation – Generates organized project briefs from unstructured requests.

Deliverables Checklist Generation – Creates a checklist of expected project deliverables.

Prioritized Client Clarification Questions – Generates questions to resolve uncertainties.

Editable Generated Briefs – Allows users to modify generated project briefs.

Copy Functionality – Allows users to copy generated brief content.

Download Functionality – Allows users to download generated project briefs.

Scope Change Detection – Compares updated client requests with the original project brief and identifies newly added, modified, and removed requirements with supporting evidence.

Client Response Integration – Incorporates client responses to clarification questions and updates the existing project brief based on the provided information.

Acceptance Criteria Generation – Generates measurable completion criteria for confirmed requirements and deliverables.

Local Request History – Stores previous project requests and generated briefs in browser Local Storage for later access.

Technology Stack

Frontend:

React

Vite

JavaScript

CSS

Backend:

Python

FastAPI

Pydantic

AI Integration:

Google Gemini API

Groq API

Storage:

Browser Local Storage for request history.

Deployment:

Vercel for frontend and backend hosting.

GitHub for source code management.

System Architecture

BriefReady follows a frontend–backend architecture.

Users submit project requests through the React frontend.

The frontend communicates with the FastAPI backend through HTTP API requests.

The backend processes requests and communicates with the configured AI provider.

AI-generated responses are parsed and validated using Pydantic models.

Evidence validation and recovery mechanisms help ensure that extracted evidence is supported by the original request.

The validated project brief is returned to the frontend and displayed to the user.

Additional modules support scope change detection, client response integration, and acceptance criteria generation.

Previous requests and generated briefs can be stored locally in the user's browser.

AI Models and API Providers

BriefReady integrates multiple AI providers:

Google Gemini – Primary AI provider, using Gemini 3.5 Flash Lite with Gemini 3.8 Flash as an alternative.

Groq – Alternative AI provider using the openai/gpt-oss-20b model.

The application uses structured response validation to maintain the expected project brief format.

Project Structure

BriefReady/
│
├── backend/
│   ├── main.py
│   ├── models.py
│   ├── requirements.txt
│   └── services/
│       ├── brief_generator.py
│       ├── scope_analyzer.py
│       ├── client_response.py
│       └── acceptance_criteria.py
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   └── App.css
│   └── package.json
│
├── .gitignore
└── README.md

Prerequisites

Before running the project locally, install:

Python and the version supported by the backend dependencies.

Node.js and npm.

Git.

API credentials for the supported AI provider or providers.

Installation and Setup

1. Clone the Repository

git clone https://github.com/NivruthaNarayanam/BriefReady.git
cd BriefReady

2. Backend Setup

Navigate to the backend directory:

cd backend

Create a Python virtual environment:

python -m venv venv

Activate the virtual environment on Windows:

venv\Scripts\activate

On macOS/Linux:

source venv/bin/activate

Install the backend dependencies:

pip install -r requirements.txt

Configure the required AI provider API credentials using the environment variable names expected by the backend configuration.

Start the backend:

uvicorn main:app --reload --port 8000

The backend will be available at:

http://localhost:8000

Interactive API documentation:

http://localhost:8000/docs

3. Frontend Setup

Open another terminal and navigate to the frontend directory:

cd BriefReady/frontend

If you are already in the project root, use:

cd frontend

Install the dependencies:

npm install

Create a .env file in the frontend directory and configure the backend URL:

VITE_API_URL=http://localhost:8000

Start the frontend development server:

npm run dev

The frontend will be available at:

http://localhost:5173

Environment Configuration

The application requires appropriate API credentials for AI model communication.

Configure the required Gemini and Groq API credentials in the backend environment according to the variable names used in the backend source code.

For the frontend, configure:

VITE_API_URL=http://localhost:8000

Do not commit API keys, passwords, or .env files to the public repository.

Testing

The application was tested through:

Manual functional testing of the main application workflow.

Backend validation tests.

API testing using FastAPI Swagger UI.

Evidence extraction and validation tests.

Contradiction detection and filtering tests.

AI provider response handling tests.

Testing of Scope Change Detection, Client Response Integration, and Acceptance Criteria Generation on the deployed application.

Identified issues involving evidence recovery, structured response validation, contradiction filtering, and AI provider schema compatibility were addressed during development.

Deployment

The frontend and FastAPI backend are deployed on Vercel.

Live application:

https://briefready-swart.vercel.app/

Backend API documentation:

https://briefreadybackend.vercel.app/docs

Future Development

Future development will focus on:

Collaborative Project Management – Introducing shared project workspaces, user authentication, role-based access, and collaborative requirement management.

External Project Management Integrations – Connecting BriefReady with platforms such as Trello and Jira to transfer confirmed requirements, deliverables, and acceptance criteria into project tasks.

Project Information

Project Name: BriefReady

Hackathon: CodeAstra India 2026

Source Code: https://github.com/NivruthaNarayanam/BriefReady

Live Application: https://briefready-swart.vercel.app/
