import { useState } from "react";
import "./App.css";


const ANALYSIS_STEPS = [
  {
    number: "01",
    title: "Overview",
    subtitle: "Understand the project",
  },
  {
    number: "02",
    title: "Requirements",
    subtitle: "Review what is known",
  },
  {
    number: "03",
    title: "Planning",
    subtitle: "Identify what is needed",
  },
  {
    number: "04",
    title: "Questions",
    subtitle: "Clarify with the client",
  },
];


// ========================================
// MAIN APPLICATION
// ========================================

function App() {
  const [requestText, setRequestText] = useState("");
  const [brief, setBrief] = useState(null);
  console.log("CURRENT BRIEF STATE:", brief);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  // Scope Change Detection
const [originalRequest, setOriginalRequest] = useState("");
const [originalBrief, setOriginalBrief] = useState(null);
const [updatedRequest, setUpdatedRequest] = useState("");
const [scopeAnalysis, setScopeAnalysis] = useState(null);
const [scopeLoading, setScopeLoading] = useState(false);
const [scopeError, setScopeError] = useState("");
const [scopeCorrections, setScopeCorrections] = useState({});
const [manualScopeChanges, setManualScopeChanges] = useState([]);
const [manualChangeForm, setManualChangeForm] = useState({
  category: "added",
  original_requirement: "",
  updated_requirement: "",
  explanation: "",
});
// Reviewed Scope Report
const [reviewedReport, setReviewedReport] = useState(null);
const [reviewLoading, setReviewLoading] = useState(false);
const [reviewError, setReviewError] = useState("");

// Scope Impact Analysis
const [impactAnalysis, setImpactAnalysis] = useState(null);
const [impactLoading, setImpactLoading] = useState(false);
const [impactError, setImpactError] = useState("");
const [updatedBriefResult, setUpdatedBriefResult] = useState(null);
const [updatedBriefLoading, setUpdatedBriefLoading] = useState(false);
const [updatedBriefError, setUpdatedBriefError] = useState("");
// Client Response Integration
const [clientAnswers, setClientAnswers] = useState({});
const [clientResponseLoading, setClientResponseLoading] = useState(false);
const [clientResponseError, setClientResponseError] = useState("");
const [clientResponseOutcomes, setClientResponseOutcomes] = useState([]);
// Acceptance Criteria Generation
const [acceptanceCriteria, setAcceptanceCriteria] = useState([]);
const [acceptanceCriteriaLoading, setAcceptanceCriteriaLoading] = useState(false);
const [acceptanceCriteriaError, setAcceptanceCriteriaError] = useState("");
// REQUEST HISTORY
const [requestHistory, setRequestHistory] = useState(() => {
  try {
    return JSON.parse(
      localStorage.getItem("briefready_history") || "[]"
    );
  } catch {
    return [];
  }
});

const [showHistory, setShowHistory] = useState(false);
// ========================================
// CLIENT RESPONSE INTEGRATION
// ========================================

const integrateClientResponses = async () => {
  if (!brief) {
    setClientResponseError("Please generate a project brief first.");
    return;
  }

  const responses = (brief.client_questions || [])
    .map((item, index) => ({
      question: item.question,
      answer: (clientAnswers[index] || "").trim(),
    }))
    .filter((item) => item.answer.length > 0);

  if (responses.length === 0) {
    setClientResponseError(
      "Please enter at least one client response."
    );
    return;
  }

  setClientResponseLoading(true);
  setClientResponseError("");
  setClientResponseOutcomes([]);

  try {
    const response = await fetch(
      `${import.meta.env.VITE_API_URL}/integrate-client-responses`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          project_brief: brief,
          responses,
        }),
      }
    );

    const data = await response.json();
    console.log("API RESPONSE:", data);
console.log("Is response an object:", typeof data === "object");

    if (!response.ok) {
      const message =
        typeof data.detail === "string"
          ? data.detail
          : data.detail?.message ||
            "Unable to integrate client responses. Please try again.";

      throw new Error(message);
    }

    setBrief(data.updated_brief);
setClientAnswers({});
setClientResponseOutcomes(data.response_outcomes);

  } catch (err) {
    if (err instanceof TypeError) {
      setClientResponseError(
        "Unable to connect to BriefReady. Please check whether the backend is running."
      );
    } else {
      setClientResponseError(err.message);
    }
  } finally {
    setClientResponseLoading(false);
  }
};
const generateAcceptanceCriteria = async () => {
  if (!brief) {
    setAcceptanceCriteriaError(
      "Please generate a project brief first."
    );
    return;
  }

  if (!brief.confirmed_requirements?.length) {
    setAcceptanceCriteriaError(
      "There are no confirmed requirements to generate acceptance criteria for."
    );
    return;
  }

  setAcceptanceCriteriaLoading(true);
  setAcceptanceCriteriaError("");
  setAcceptanceCriteria([]);

  try {
    const response = await fetch(
      `${import.meta.env.VITE_API_URL}/generate-acceptance-criteria`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          project_brief: brief,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      const message =
        typeof data.detail === "string"
          ? data.detail
          : data.detail?.message ||
            "Unable to generate acceptance criteria. Please try again.";

      throw new Error(message);
    }

    setAcceptanceCriteria(data.acceptance_criteria || []);

  } catch (err) {
    if (err instanceof TypeError) {
      setAcceptanceCriteriaError(
        "Unable to connect to BriefReady. Please check whether the backend is running."
      );
    } else {
      setAcceptanceCriteriaError(err.message);
    }
  } finally {
    setAcceptanceCriteriaLoading(false);
  }
};


  // ========================================
  // UPDATE FUNCTIONS
  // ========================================

  const updateBriefField = (field, value) => {
    setBrief((previous) => ({
      ...previous,
      [field]: value,
    }));
  };


  const updateArrayItem = (field, index, key, value) => {
    setBrief((previous) => ({
      ...previous,
      [field]: (previous[field] || []).map((item, i) =>
        i === index ? { ...item, [key]: value } : item
      ),
    }));
  };


  // ========================================
  // GENERATE PROJECT BRIEF
  // ========================================

  const generateBrief = async () => {
    const trimmedRequest = requestText.trim();

    if (!trimmedRequest) {
      setError("Please enter your project requirements.");
      return;
    }

    if (trimmedRequest.length < 20) {
      setError(
        "Please provide at least 20 characters describing your project."
      );
      return;
    }

    if (trimmedRequest.length > 12000) {
      setError("Your project request cannot exceed 12,000 characters.");
      return;
    }

    setLoading(true);
setError("");
setBrief(null);
setClientAnswers({});
setClientResponseOutcomes([]);
setClientResponseError("");

    try {
      const response = await fetch(
        `${import.meta.env.VITE_API_URL}/generate-brief`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            request_text: trimmedRequest,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        let message = "Something went wrong. Please try again.";

        if (response.status === 422) {
          message =
            typeof data.detail === "string"
              ? data.detail
              : data.detail?.message ||
                data.detail?.[0]?.msg ||
                "Please check your project request and try again.";
        } else if (response.status === 503) {
          message =
            data.detail?.message ||
            "Our AI service is temporarily unavailable. Please try again shortly.";
        } else if (response.status === 500) {
          message =
            data.detail?.message ||
            "Something went wrong on our server. Please try again.";
        }

        throw new Error(message);
      }

      setBrief(data);
      setOriginalRequest(trimmedRequest);
setOriginalBrief(JSON.parse(JSON.stringify(data)));
// Save generated request to local history
const historyItem = {
  id: Date.now(),
  request: trimmedRequest,
  brief: data,
  createdAt: new Date().toISOString(),
};

setRequestHistory((previousHistory) => {
  const updatedHistory = [
    historyItem,
    ...previousHistory,
  ];

  localStorage.setItem(
    "briefready_history",
    JSON.stringify(updatedHistory)
  );

  return updatedHistory;
});
      setActiveStep(0);
      

      setTimeout(() => {
        document.getElementById("results")?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      }, 150);

    } catch (err) {
      if (err instanceof TypeError) {
        setError(
          "Unable to connect to BriefReady. Please check whether the backend is running."
        );
      } else {
        setError(err.message);
      }
    } finally {
      setLoading(false);
    }
  };
 // ========================================
// DETECT SCOPE CHANGES
// ========================================

const compareScopeChanges = async () => {
  const trimmedUpdatedRequest = updatedRequest.trim();

  if (!originalRequest || !originalBrief) {
    setScopeError(
      "Original project brief is unavailable. Please generate a brief first."
    );
    return;
  }

  if (!trimmedUpdatedRequest) {
    setScopeError("Please enter the updated client request.");
    return;
  }

  if (trimmedUpdatedRequest.length < 20) {
    setScopeError("Please provide at least 20 characters.");
    return;
  }

  if (trimmedUpdatedRequest.length > 12000) {
    setScopeError(
      "The updated request cannot exceed 12,000 characters."
    );
    return;
  }

  setScopeLoading(true);
  setScopeError("");

  // Clear previous analysis and review results.
  setScopeAnalysis(null);
  setScopeCorrections({});
  setManualScopeChanges([]);
  setReviewedReport(null);
  setReviewError("");
  setImpactAnalysis(null);
  setImpactError("");

  try {
    const response = await fetch(
      `${import.meta.env.VITE_API_URL}/detect-scope-changes`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          original_request: originalRequest,
          original_brief: originalBrief,
          updated_request: trimmedUpdatedRequest,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      const message =
        typeof data.detail === "string"
          ? data.detail
          : data.detail?.message ||
            "Unable to compare the project requests. Please try again.";

      throw new Error(message);
    }

    setScopeAnalysis(data);

  } catch (err) {
    if (err instanceof TypeError) {
      setScopeError(
        "Unable to connect to BriefReady. Please check your connection."
      );
    } else {
      setScopeError(err.message);
    }
  } finally {
    setScopeLoading(false);
  }
};


// ========================================
// GENERATE REVIEWED SCOPE REPORT
// ========================================

const generateReviewedScopeReport = async () => {
  if (!scopeAnalysis) {
    setReviewError("Please detect scope changes first.");
    return;
  }

  setReviewLoading(true);
  setReviewError("");
  setReviewedReport(null);
  setImpactAnalysis(null);
  setImpactError("");

  try {
    const response = await fetch(
      `${import.meta.env.VITE_API_URL}/review-scope-changes`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          scope_request: {
            original_request: originalRequest,
            original_brief: originalBrief,
            updated_request: updatedRequest.trim(),
          },
          ai_analysis: scopeAnalysis,
          corrections: scopeCorrections,
          manual_changes: manualScopeChanges.map(
            ({
              category,
              original_requirement,
              updated_requirement,
              explanation,
            }) => ({
              category,
              original_requirement,
              updated_requirement,
              explanation,
              source: "user_added",
            })
          ),
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail?.message ||
        data.detail ||
        "Unable to generate reviewed scope report."
      );
    }

    setReviewedReport(data);

  } catch (err) {
    setReviewError(err.message);
  } finally {
    setReviewLoading(false);
  }
};


// ========================================
// ANALYZE SCOPE IMPACT
// ========================================

const analyzeScopeImpact = async () => {
  if (!reviewedReport) {
    setImpactError(
      "Please generate the reviewed scope report first."
    );
    return;
  }

  setImpactLoading(true);
  setImpactError("");
  setImpactAnalysis(null);

  try {
    const response = await fetch(
      `${import.meta.env.VITE_API_URL}/analyze-scope-impact`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          original_request: originalRequest,
          updated_request: updatedRequest.trim(),
          reviewed_report: reviewedReport,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail?.message ||
        data.detail ||
        "Unable to analyze scope impact."
      );
    }

    setImpactAnalysis(data);

  } catch (err) {
    setImpactError(err.message);
  } finally {
    setImpactLoading(false);
  }
};
// ========================================
// GENERATE UPDATED PROJECT BRIEF
// ========================================

const generateUpdatedBrief = async () => {
  if (!originalBrief || !reviewedReport || !impactAnalysis) {
    setUpdatedBriefError(
      "Please complete the original brief, scope review, and impact analysis first."
    );
    return;
  }

  setUpdatedBriefLoading(true);
  setUpdatedBriefError("");
  setUpdatedBriefResult(null);

  try {
    const response = await fetch(
      `${import.meta.env.VITE_API_URL}/generate-updated-brief`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          scope_request: {
            original_request: originalRequest,
            original_brief: originalBrief,
            updated_request: updatedRequest.trim(),
          },
          reviewed_report: reviewedReport,
          impact_analysis: impactAnalysis,
        }),
      }
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail?.message ||
        data.detail ||
        "Unable to generate the updated project brief."
      );
    }

    setUpdatedBriefResult(data);

  } catch (err) {
    setUpdatedBriefError(err.message);
  } finally {
    setUpdatedBriefLoading(false);
  }
};
// ========================================
// USER SCOPE CORRECTIONS
// ========================================

const updateScopeCorrection = (category, index, field, value) => {
  const correctionKey = `${category}-${index}`;

  setScopeCorrections((previous) => ({
    ...previous,
    [correctionKey]: {
      ...previous[correctionKey],
      [field]: value,
    },
  }));
};
// ========================================
// ADD MANUAL SCOPE CHANGE
// ========================================

const addManualScopeChange = () => {
  const {
    category,
    original_requirement,
    updated_requirement,
    explanation,
  } = manualChangeForm;

  if (!updated_requirement.trim()) {
    setScopeError("Please enter the updated requirement.");
    return;
  }

  if (
    category !== "added" &&
    !original_requirement.trim()
  ) {
    setScopeError("Please enter the original requirement.");
    return;
  }

  if (!explanation.trim()) {
    setScopeError("Please provide an explanation.");
    return;
  }

  const newChange = {
    id: crypto.randomUUID(),
    category,
    original_requirement: original_requirement.trim(),
    updated_requirement: updated_requirement.trim(),
    explanation: explanation.trim(),
    source: "user_added",
  };

  setManualScopeChanges((previous) => [
    ...previous,
    newChange,
  ]);

  setManualChangeForm({
    category: "added",
    original_requirement: "",
    updated_requirement: "",
    explanation: "",
  });

  setScopeError("");
};


  // ========================================
  // CREATE EXPORTABLE BRIEF
  // ========================================

  const getBriefText = () => {
    if (!brief) return "";

    const formatItems = (
      items,
      formatter,
      emptyMessage = "None identified."
    ) =>
      (items || []).map(formatter).join("\n\n") || emptyMessage;

    return `
BRIEFREADY - PROJECT BRIEF

PROJECT TITLE
${brief.project_title}

PROJECT SUMMARY
${brief.summary}


========================================
BUSINESS OBJECTIVES
========================================

${formatItems(
  brief.business_objectives,
  (item) =>
    `- ${item.text}\n  Evidence: ${item.evidence}\n  Priority: ${item.priority}`
)}


========================================
CONFIRMED REQUIREMENTS
========================================

${formatItems(
  brief.confirmed_requirements,
  (item) =>
    `- ${item.text}\n  Evidence: ${item.evidence}\n  Priority: ${item.priority}`
)}


========================================
UNCLEAR WORDING
========================================

${formatItems(
  brief.unclear_wording,
  (item) =>
    `- ${item.phrase}\n  Evidence: ${item.evidence}\n  Explanation: ${item.why_unclear}`
)}


========================================
DETECTED CONTRADICTIONS
========================================

${formatItems(
  brief.contradictions,
  (item) =>
    `- Requirement 1: ${item.requirement_1}\n  Evidence: ${item.evidence_1}\n  Requirement 2: ${item.requirement_2}\n  Evidence: ${item.evidence_2}\n  Explanation: ${item.explanation}`,
  "No contradictions identified."
)}


========================================
MISSING INFORMATION
========================================

${formatItems(
  brief.missing_information,
  (item) =>
    `- ${item.topic}\n  Why needed: ${item.why_needed}\n  Priority: ${item.priority}`
)}


========================================
PENDING DECISIONS
========================================

${formatItems(
  brief.pending_decisions,
  (item) =>
    `- ${item.topic}\n  Why needed: ${item.why_needed}\n  Options: ${(item.options || []).join(", ")}`
)}


========================================
FEASIBILITY RISKS
========================================

${formatItems(
  brief.feasibility_risks,
  (item) =>
    `- Category: ${item.category}\n  Risk: ${item.risk}\n  Explanation: ${item.explanation}\n  Evidence: ${(item.evidence || []).join("; ")}`,
  "No significant feasibility risks identified."
)}


========================================
DELIVERABLES CHECKLIST
========================================

${formatItems(
  brief.deliverables_checklist,
  (item) =>
    `- ${item.title}\n  Description: ${item.description}\n  Classification: ${item.classification}`
)}


========================================
OPTIONAL AI RECOMMENDATIONS
========================================

${formatItems(
  brief.optional_recommendations,
  (item) =>
    `- ${item.title}\n  Reason: ${item.reason}\n  Potential benefit: ${item.potential_benefit}`,
  "No optional recommendations."
)}


========================================
QUESTIONS FOR THE CLIENT
========================================

${formatItems(
  (brief.client_questions || []).map((item, index) => ({
    ...item,
    number: index + 1,
  })),
  (item) =>
    `${item.number}. ${item.question}\n   Reason: ${item.reason}\n   Related to: ${item.related_to || "General"}\n   Priority: ${item.priority}`
)}


========================================
ORIGINAL CLIENT REQUEST
========================================

${brief.original_request}
`;
  };


  // ========================================
  // COPY BRIEF
  // ========================================

  const copyBrief = async () => {
    try {
      await navigator.clipboard.writeText(getBriefText());

      setCopied(true);

      setTimeout(() => {
        setCopied(false);
      }, 2000);

    } catch {
      alert(
        "Unable to copy. Please check browser clipboard permissions."
      );
    }
  };


  // ========================================
  // DOWNLOAD BRIEF
  // ========================================

  const downloadBrief = () => {
    const blob = new Blob([getBriefText()], {
      type: "text/plain;charset=utf-8",
    });

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;
    link.download = "BriefReady_Project_Brief.txt";

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);

    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };


  // ========================================
  // START NEW ANALYSIS
  // ========================================

  const startNewBrief = () => {
    setBrief(null);
    setClientAnswers({});
setClientResponseOutcomes([]);
setClientResponseError("");
    setRequestText("");
    setError("");
    setCopied(false);
    setActiveStep(0);
    setOriginalRequest("");
setOriginalBrief(null);
setUpdatedRequest("");
setScopeAnalysis(null);
setScopeLoading(false);
setScopeError("");
setScopeCorrections({});
setManualScopeChanges([]);
setReviewedReport(null);
setReviewLoading(false);
setReviewError("");
setImpactAnalysis(null);
setImpactLoading(false);
setImpactError("");
setUpdatedBriefResult(null);
setUpdatedBriefLoading(false);
setUpdatedBriefError("");
setManualChangeForm({
  category: "added",
  original_requirement: "",
  updated_requirement: "",
  explanation: "",
});

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  };
  // ========================================
// OPEN SAVED REQUEST
// ========================================

const openHistoryItem = (item) => {
  setRequestText(item.request);
  setBrief(item.brief);
    setClientAnswers({});
  setClientResponseOutcomes([]);
  setClientResponseError("");
  setOriginalRequest(item.request);
  setOriginalBrief(
    JSON.parse(JSON.stringify(item.brief))
  );

  setError("");
  setCopied(false);
  setActiveStep(0);

  // Reset scope analysis from the previous project
  setUpdatedRequest("");
  setScopeAnalysis(null);
  setScopeCorrections({});
  setManualScopeChanges([]);
  setReviewedReport(null);
  setImpactAnalysis(null);

  // Reset updated brief results
  setUpdatedBriefResult(null);
  setUpdatedBriefError("");

  setShowHistory(false);

  setTimeout(() => {
    document.getElementById("results")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, 150);
};


// ========================================
// DELETE HISTORY ITEM
// ========================================

const deleteHistoryItem = (id) => {
  setRequestHistory((previousHistory) => {
    const updatedHistory = previousHistory.filter(
      (item) => item.id !== id
    );

    localStorage.setItem(
      "briefready_history",
      JSON.stringify(updatedHistory)
    );

    return updatedHistory;
  });
};


  // ========================================
  // ANALYSIS STATISTICS
  // ========================================

  const categories = [
    {
      label: "Confirmed",
      description: "Explicitly requested",
      count: brief?.confirmed_requirements?.length || 0,
      color: "green",
    },
    {
      label: "Unclear",
      description: "Needs clarification",
      count: brief?.unclear_wording?.length || 0,
      color: "amber",
    },
    {
      label: "Missing",
      description: "Information needed",
      count: brief?.missing_information?.length || 0,
      color: "orange",
    },
    {
      label: "Decisions",
      description: "Client choices pending",
      count: brief?.pending_decisions?.length || 0,
      color: "blue",
    },
    {
      label: "Conflicts",
      description: "Contradictory instructions",
      count: brief?.contradictions?.length || 0,
      color: "red",
    },
  ];


  // ========================================
  // STEP NAVIGATION
  // ========================================

  const goToStep = (step) => {
    if (step < 0 || step >= ANALYSIS_STEPS.length) return;

    setActiveStep(step);

    window.scrollTo({
      top: 0,
      behavior: "smooth",
    });
  };


  // ========================================
  // WELCOME SCREEN
  // ========================================
  const renderReviewedItems = (items) => {
  if (!items || items.length === 0) {
    return <p className="empty-scope-message">No findings in this category.</p>;
  }

  return items.map((item, index) => (
    <article className="reviewed-scope-item" key={index}>
      {item.original_requirement && (
        <p>
          <strong>Original:</strong> {item.original_requirement}
        </p>
      )}

      <p>
        <strong>Updated:</strong> {item.updated_requirement}
      </p>

      <p>
        <strong>Explanation:</strong> {item.explanation}
      </p>
    </article>
  ));
};

  return (
    <div className="app">

      <header className="navbar">
        <div className="nav-inner">

          <button className="brand" onClick={startNewBrief}>
            <span className="brand-mark">B</span>
            <span>BriefReady</span>
          </button>

         <div className="nav-right">
  <span className="nav-indicator"></span>
  AI-powered requirement analysis

  <button
    type="button"
    className="history-toggle-button"
    onClick={() => setShowHistory((previous) => !previous)}
  >
    {showHistory ? "Close History" : `Request History (${requestHistory.length})`}
  </button>
</div>

        </div>
      </header>


      <main className="container">

        {!brief && (

          <section className="welcome-screen">

            <div className="hero">

              <div className="eyebrow">
                <span className="eyebrow-line"></span>
                SMARTER PROJECT PLANNING
                <span className="eyebrow-line"></span>
              </div>

              <h1>
                Turn vague ideas
                <br />
                into <span>clear project briefs.</span>
              </h1>

              <p>
                Stop guessing what your client really wants.
                Identify confirmed requirements, uncover missing details
                and clarify expectations before development begins.
              </p>

             <div className="hero-highlights">
  <span>✓ Evidence-based analysis</span>
  <span>✓ Editable project briefs</span>
  <span>✓ Continuous project refinement</span>
  </div>
</div>


            <div className="input-section">

              <div className="input-heading">

                <div className="input-heading-main">
                  <span className="step-label">
                    STEP 01 · START HERE
                  </span>

                  <h2>What are you building?</h2>

                  <p>
                    Paste the client's message or describe the project
                    in your own words.
                  </p>
                </div>

                <div className="input-icon">01</div>

              </div>


              <div className="editor-label-row">
                <label htmlFor="request">PROJECT REQUEST</label>
                <span>YOUR ORIGINAL INPUT</span>
              </div>


              <div className="request-editor">

                <textarea
                  id="request"
                  maxLength={12000}
                  placeholder={`Tell us what the client needs...

For example:
I need an e-commerce website for my handmade jewellery business. Customers should be able to browse products, view prices and make online payments. The website should work well on mobile phones. I want a modern design, and I need it completed soon.

You don't need to have all the answers yet. BriefReady will help identify what's missing.`}
                  value={requestText}
                  onChange={(e) => setRequestText(e.target.value)}
                  disabled={loading}
                />

                <div className="editor-footer">

                  <span>
                    ✦ Include whatever details you currently know.
                  </span>

                  <span className="character-count">
                    {requestText.length.toLocaleString()} / 12,000
                  </span>

                </div>

              </div>


              {error && (
                <div className="error-message" role="alert">
                  <span>!</span>
                  {error}
                </div>
              )}


              <div className="generate-row">

                <div className="privacy-note">
                  <span>✦</span>
                  AI analysis · Structured results · Fully editable
                </div>

                <button
                  className="generate-button"
                  onClick={generateBrief}
                  disabled={loading}
                >

                  {loading ? (
                    <>
                      <span className="button-spinner"></span>
                      Analysing your request...
                    </>
                  ) : (
                    <>
                      Generate project brief
                      <span className="button-arrow">→</span>
                    </>
                  )}

                </button>

              </div>


              {loading && (
                <div className="loading-note">
                  <div className="loading-line"></div>

                  <p>
                    Analysing requirements, uncertainties and missing details...
                  </p>
                </div>
              )}

            </div>
           {/\* HOW IT WORKS \*/}

\<div className="how-it-works">

&#x20; \<div className="how-heading">
&#x20;   \<span className="step-label">SIMPLE WORKFLOW\</span>


<h2>Clarity at every stage.</h2>

<p>
  Three steps between a client message and a structured brief.
</p>


&#x20; \</div>

&#x20; \<div className="steps-grid">


<div className="step-card">
  <div className="step-card-top">
    <span className="step-card-number">01</span>
    <span className="step-card-icon">↗</span>
  </div>

  <h3>Submit a request</h3>

  <p>
    Paste the client's message or project description.
  </p>
</div>

<div className="step-card">
  <div className="step-card-top">
    <span className="step-card-number">02</span>
    <span className="step-card-icon">⌕</span>
  </div>

  <h3>Analyse requirements</h3>

  <p>
    Identify confirmed details, unclear wording and gaps.
  </p>
</div>

<div className="step-card">
  <div className="step-card-top">
    <span className="step-card-number">03</span>
    <span className="step-card-icon">✓</span>
  </div>

  <h3>Prepare your brief</h3>

  <p>
    Review, edit and download an organised project brief.
  </p>
</div>


&#x20; \</div>

\</div>

{/\* ROUND 3 FEATURES \*/}

\<section className="advanced-features">

&#x20; \<div className="how-heading">
&#x20;   \<span className="step-label">
&#x20;     MORE THAN REQUIREMENT ANALYSIS
&#x20;   \</span>


<h2>Keep your projects on track.</h2>

<p>
  BriefReady supports your project beyond the initial brief,
  helping you manage changes, clarify decisions and define completion.
</p>


&#x20; \</div>

&#x20; \<div className="advanced-features-grid">

<article className="advanced-feature-card">
  <span className="advanced-feature-number">01</span>
  <div className="advanced-feature-icon">↔</div>

  <h3>Scope Change Detection</h3>

  <p>
    Compare updated client requests with the original brief.
    Identify added, modified and removed requirements with supporting evidence.
  </p>

  <span className="feature-tag">Track project changes</span>
</article>

<article className="advanced-feature-card">
  <span className="advanced-feature-number">02</span>
  <div className="advanced-feature-icon">✉</div>

  <h3>Client Response Integration</h3>

  <p>
    Enter client answers to clarification questions and
    update the project brief using their responses.
  </p>

  <span className="feature-tag">Resolve uncertainties</span>
</article>

<article className="advanced-feature-card">
  <span className="advanced-feature-number">03</span>
  <div className="advanced-feature-icon">✓</div>

  <h3>Acceptance Criteria</h3>

  <p>
    Generate measurable criteria for confirmed requirements
    to help determine when project deliverables are complete.
  </p>

  <span className="feature-tag">Verify project completion</span>
</article>


&#x20; \</div>

\</section>

\</section> )}

{/* REQUEST HISTORY */}

{showHistory && (

 <section className="request-history-section history-page">

<div className="history-header">
  <div>
    <h2>Request History</h2>
    <p>Access your previously generated project briefs.</p>
  </div>

  <button
    type="button"
    onClick={() => setShowHistory(false)}
  >
    ← Back to Workspace
  </button>
</div>

{requestHistory.length === 0 ? (

  <p className="empty-history">
    No saved requests yet. Your generated project briefs
    will appear here.
  </p>

) : (

  <div className="history-list">

    {requestHistory.map((item) => (

      <article className="history-card" key={item.id}>

        <div className="history-card-content">

          <h3>
            {item.brief?.project_title || "Untitled Project"}
          </h3>

          <p>
            {item.request.length > 150
              ? `${item.request.slice(0, 150)}...`
              : item.request}
          </p>

          <small>
            {new Date(item.createdAt).toLocaleString()}
          </small>

        </div>

        <div className="history-actions">

          <button
            type="button"
            onClick={() => openHistoryItem(item)}
          >
            Open Brief
          </button>

          <button
            type="button"
            onClick={() => deleteHistoryItem(item.id)}
          >
            Delete
          </button>

        </div>

      </article>

    ))}

  </div>

)}


\</section>

)}


        {/* ========================================
            GENERATED ANALYSIS
        ======================================== */}

        {brief && (

          <section className="results" id="results">


            {/* RESULTS HEADER */}

            <div className="results-topline">

              <div>
                <span className="step-label">
                  PROJECT ANALYSIS · COMPLETE
                </span>

                <h1>Project analysis</h1>

                <p>
                  Review your results one step at a time.
                </p>
              </div>

              <button
                className="new-brief-button"
                onClick={startNewBrief}
              >
                + New analysis
              </button>

            </div>


            {/* PROGRESS NAVIGATION */}

            <div className="analysis-navigation">

              <div className="analysis-progress-track">

                <div
                  className="analysis-progress-fill"
                  style={{
                    width: `${(activeStep / 3) * 100}%`,
                  }}
                />

              </div>


              <div className="analysis-step-list">

                {ANALYSIS_STEPS.map((step, index) => (

                  <button
                    key={step.number}
                    type="button"
                    className={`analysis-step ${
                      activeStep === index ? "active" : ""
                    } ${
                      activeStep > index ? "completed" : ""
                    }`}
                    onClick={() => goToStep(index)}
                    aria-current={
                      activeStep === index ? "step" : undefined
                    }
                  >

                    <span className="analysis-step-number">
                      {activeStep > index ? "✓" : step.number}
                    </span>

                    <span className="analysis-step-text">
                      <strong>{step.title}</strong>
                      <small>{step.subtitle}</small>
                    </span>

                  </button>

                ))}

              </div>

            </div>


            {/* ========================================
                STEP 01 — PROJECT OVERVIEW
            ======================================== */}

            {activeStep === 0 && (

              <div className="wizard-page">

                <PageHeading
                  eyebrow="STEP 01 · PROJECT OVERVIEW"
                  title="Start with the big picture."
                  description="A quick overview of the project and what the AI identified in the client's request."
                />


                <div className="brief-header">

                  <div className="brief-header-label">
                    <span className="nav-indicator"></span>
                    GENERATED PROJECT BRIEF
                  </div>


                  <label className="field-label">
                    PROJECT TITLE
                  </label>

                  <input
                    className="edit-title"
                    value={brief.project_title || ""}
                    onChange={(e) =>
                      updateBriefField("project_title", e.target.value)
                    }
                  />


                  <label
                    className="field-label"
                    htmlFor="brief-summary"
                  >
                    PROJECT SUMMARY
                  </label>

                  <textarea
                    id="brief-summary"
                    className="summary-editor"
                    value={brief.summary || ""}
                    onChange={(e) =>
                      updateBriefField("summary", e.target.value)
                    }
                  />


                  <div className="brief-meta">
                    <span>✎ Editable document</span>
                    <span>·</span>
                    <span>
                      {(brief.original_request || "").length.toLocaleString()} characters analysed
                    </span>
                  </div>

                </div>


                {/* ANALYSIS OVERVIEW */}

                <div className="overview">

                  <div className="overview-heading">

                    <div>
                      <span className="step-label">AT A GLANCE</span>
                      <h2>Analysis overview</h2>
                    </div>

                    <span className="overview-note">
                      Your request, broken down.
                    </span>

                  </div>


                  <div className="overview-grid">

                    {categories.map((category) => (

                      <div
                        className={`overview-card ${category.color}`}
                        key={category.label}
                      >

                        <span className="overview-number">
                          {category.count}
                        </span>

                        <span className="overview-label">
                          {category.label}
                        </span>

                        <span className="overview-description">
                          {category.description}
                        </span>

                      </div>

                    ))}

                  </div>

                </div>


                {/* BUSINESS OBJECTIVES */}

                <BriefSection
                  number="01"
                  title="Business objectives"
                  subtitle="The outcomes the client wants to achieve through this project."
                  count={(brief.business_objectives || []).length}
                  color="blue"
                  items={brief.business_objectives || []}
                  field="business_objectives"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Business objective"
                        value={item.text}
                        onChange={(value) => update("text", value)}
                        multiline
                      />

                      <Field
                        label="Supporting evidence from client"
                        value={item.evidence}
                        onChange={(value) => update("evidence", value)}
                        multiline
                      />

                      <Field
                        label="Priority"
                        value={item.priority}
                        onChange={(value) => update("priority", value)}
                        select
                        options={["high", "medium", "low"]}
                      />
                      <Field
  label="Client's response"
  value={clientAnswers[index] || ""}
  onChange={(value) =>
    setClientAnswers((previous) => ({
      ...previous,
      [index]: value,
    }))
  }
  multiline
/>

                    </>
                  )}
                />


                {/* ORIGINAL REQUEST */}

                <details className="original-request">

                  <summary>

                    <div>
                      <span className="step-label">SOURCE MATERIAL</span>

                      <h3>Original client request</h3>

                      <p>
                        View the exact text submitted for analysis.
                      </p>
                    </div>

                    <span className="expand-indicator">+</span>

                  </summary>


                  <div className="original-request-content">
                    {brief.original_request}
                  </div>

                </details>

              </div>

            )}


            {/* ========================================
                STEP 02 — REQUIREMENTS ANALYSIS
            ======================================== */}

            {activeStep === 1 && (

              <div className="wizard-page">

                <PageHeading
                  eyebrow="STEP 02 · REQUIREMENTS ANALYSIS"
                  title="What do we actually know?"
                  description="Separate explicit client instructions from unclear wording and conflicting expectations."
                />


                <BriefSection
                  number="01"
                  title="Confirmed requirements"
                  subtitle="What the client explicitly requested."
                  count={(brief.confirmed_requirements || []).length}
                  color="green"
                  items={brief.confirmed_requirements || []}
                  field="confirmed_requirements"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Requirement"
                        value={item.text}
                        onChange={(value) => update("text", value)}
                      />

                      <Field
                        label="Supporting evidence from client"
                        value={item.evidence}
                        onChange={(value) => update("evidence", value)}
                        multiline
                      />

                      <Field
                        label="Priority"
                        value={item.priority}
                        onChange={(value) => update("priority", value)}
                        select
                        options={["high", "medium", "low"]}
                      />

                    </>
                  )}
                />


                <BriefSection
                  number="02"
                  title="Unclear wording"
                  subtitle="Terms and expectations that need clarification."
                  count={(brief.unclear_wording || []).length}
                  color="amber"
                  items={brief.unclear_wording || []}
                  field="unclear_wording"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="Unclear phrase"
                        value={item.phrase}
                        onChange={(value) => update("phrase", value)}
                      />

                      <Field
                        label="Original evidence"
                        value={item.evidence}
                        onChange={(value) => update("evidence", value)}
                        multiline
                      />

                      <Field
                        label="Why clarification is needed"
                        value={item.why_unclear}
                        onChange={(value) => update("why_unclear", value)}
                        multiline
                      />

                    </>
                  )}
                />


                <BriefSection
                  number="03"
                  title="Detected contradictions"
                  subtitle="Conflicting instructions that need resolution."
                  count={(brief.contradictions || []).length}
                  color="red"
                  items={brief.contradictions || []}
                  field="contradictions"
                  updateItem={updateArrayItem}
                  render={(item, index, update) => (
                    <>

                      <Field
                        label="First conflicting requirement"
                        value={item.requirement_1}
                        onChange={(value) => update("requirement_1", value)}
                        multiline
                      />

                      <Field
                        label="Evidence for first requirement"
                        value={item.evidence_1}
                        onChange={(value) => update("evidence_1", value)}
                        multiline
                      />

                      <Field
                        label="Second conflicting requirement"
                        value={item.requirement_2}
                        onChange={(value) => update("requirement_2", value)}
                        multiline
                      />

                      <Field
                        label="Evidence for second requirement"
                        value={item.evidence_2}
                        onChange={(value) => update("evidence_2", value)}
                        multiline
                      />

                      <Field
                        label="Explanation"
                        value={item.explanation}
                        onChange={(value) => update("explanation", value)}
                        multiline
                      />

                    </>
                  )}
                />

              </div>

            )}


          {/* ========================================
    STEP 03 — PROJECT PLANNING
======================================== */}

{activeStep === 2 && (

  <div className="wizard-page">

    <PageHeading
      eyebrow="STEP 03 · PROJECT PLANNING"
      title="What still needs to be decided?"
      description="Identify the information, decisions and expected outputs needed to move the project forward."
    />

    <BriefSection
      number="04"
      title="Missing information"
      subtitle="Details needed before the project can be properly scoped."
      count={(brief.missing_information || []).length}
      color="orange"
      items={brief.missing_information || []}
      field="missing_information"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Information needed"
            value={item.topic}
            onChange={(value) => update("topic", value)}
          />

          <Field
            label="Why this information matters"
            value={item.why_needed}
            onChange={(value) => update("why_needed", value)}
            multiline
          />
        </>
      )}
    />

    <BriefSection
      number="05"
      title="Pending decisions"
      subtitle="Choices the client has not finalised."
      count={(brief.pending_decisions || []).length}
      color="blue"
      items={brief.pending_decisions || []}
      field="pending_decisions"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Decision topic"
            value={item.topic}
            onChange={(value) => update("topic", value)}
          />

          <Field
            label="Why a decision is needed"
            value={item.why_needed}
            onChange={(value) => update("why_needed", value)}
            multiline
          />

          <Field
            label="Possible options"
            value={(item.options || []).join(", ")}
            onChange={(value) =>
              update(
                "options",
                value.split(",").map((option) => option.trim())
              )
            }
            hint="Separate options using commas."
          />
        </>
      )}
    />

    <BriefSection
      number="06"
      title="Deliverables checklist"
      subtitle="The outputs identified for this project."
      count={(brief.deliverables_checklist || []).length}
      color="green"
      items={brief.deliverables_checklist || []}
      field="deliverables_checklist"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Deliverable"
            value={item.title}
            onChange={(value) => update("title", value)}
          />

          <Field
            label="Description"
            value={item.description}
            onChange={(value) => update("description", value)}
            multiline
          />

          <Field
            label="Classification"
            value={item.classification}
            onChange={(value) => update("classification", value)}
            select
            options={[
              "explicitly_requested",
              "inferred",
              "suggested",
            ]}
          />
        </>
      )}
    />

    <BriefSection
      number="07"
      title="Feasibility Risks"
      subtitle="Potential challenges that may affect project execution."
      count={(brief.feasibility_risks || []).length}
      color="orange"
      items={brief.feasibility_risks || []}
      field="feasibility_risks"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Risk Category"
            value={item.category}
            onChange={(value) => update("category", value)}
          />

          <Field
            label="Risk"
            value={item.risk}
            onChange={(value) => update("risk", value)}
          />

          <Field
            label="Explanation"
            value={item.explanation}
            onChange={(value) => update("explanation", value)}
            multiline
          />

          <Field
            label="Evidence"
            value={(item.evidence || []).join("\n")}
            onChange={(value) => update("evidence", value.split("\n"))}
            multiline
          />
        </>
      )}
    />

    <BriefSection
      number="08"
      title="Optional AI Recommendations"
      subtitle="Additional suggestions that could improve the project but were not explicitly requested."
      count={(brief.optional_recommendations || []).length}
      color="blue"
      items={brief.optional_recommendations || []}
      field="optional_recommendations"
      updateItem={updateArrayItem}
      render={(item, index, update) => (
        <>
          <Field
            label="Recommendation"
            value={item.title}
            onChange={(value) => update("title", value)}
          />

          <Field
            label="Reason"
            value={item.reason}
            onChange={(value) => update("reason", value)}
            multiline
          />

          <Field
            label="Potential Benefit"
            value={item.potential_benefit}
            onChange={(value) => update("potential_benefit", value)}
            multiline
          />
        </>
      )}
    />

  </div>

)}
            {/* ========================================
                STEP 04 — CLIENT QUESTIONS
            ======================================== */}

            {activeStep === 3 && (

              <div className="wizard-page">

                <PageHeading
                  eyebrow="STEP 04 · CLIENT CLARIFICATION"
                  title="Let's get the answers."
                  description="Use these questions to resolve uncertainties and establish clear expectations with the client."
                />


                <div className="questions-intro">

                  <div className="questions-intro-icon">
                    ?
                  </div>

                  <div>
                    <h3>Before development begins</h3>

                    <p>
                      These questions are generated from the gaps and
                      uncertainties identified in the project request.
                      Review and edit them before sharing with the client.
                    </p>
                  </div>

                </div>


                <BriefSection
                  number="07"
                  title="Questions for the client"
                  subtitle="Clarifications to discuss before development begins."
                  count={(brief.client_questions || []).length}
                  color="blue"
                  items={brief.client_questions || []}
                  field="client_questions"
                  updateItem={updateArrayItem}
                 render={(item, index, update) => (
  <>

    <Field
      label="Question to ask"
      value={item.question}
      onChange={(value) => update("question", value)}
      multiline
    />

    <Field
      label="Reason for asking"
      value={item.reason}
      onChange={(value) => update("reason", value)}
      multiline
    />

    <Field
      label="Related to"
      value={item.related_to || ""}
      onChange={(value) => update("related_to", value)}
    />

    <Field
      label="Priority"
      value={item.priority}
      onChange={(value) => update("priority", value)}
      select
      options={["high", "medium", "low"]}
    />

    <Field
      label="Client's response"
      value={clientAnswers[index] || ""}
      onChange={(value) =>
        setClientAnswers((previous) => ({
          ...previous,
          [index]: value,
        }))
      }
      multiline
    />

  </>
)}
                />
                {/* CLIENT RESPONSE INTEGRATION */}
                <details className="round3-feature-panel">
                  <summary className="round3-feature-summary">
  <div>
    <span className="step-label">ROUND 3 FEATURE</span>
    <h3>Client Response Integration</h3>
    <p>
      Submit client answers to resolve outstanding questions and update the brief.
    </p>
  </div>

  <div className="round3-expand-cue">
    <span>＋ Click to expand</span>
    <span className="scope-toggle-icon">+</span>
  </div>
</summary>

<div className="action-panel">

  <div>
    <span className="step-label">ROUND 3 FEATURE</span>
    <h3>Integrate Client Responses</h3>
    <p>
      Submit the client's answers to update your project brief
      and resolve outstanding questions.
    </p>
  </div>

  <button
    className="primary-button"
    onClick={integrateClientResponses}
    disabled={clientResponseLoading}
  >
    {clientResponseLoading
      ? "Integrating responses..."
      : "Submit Client Responses"}
  </button>

</div>

{clientResponseError && (
  <div className="error-message">
    {clientResponseError}
  </div>
)}

{clientResponseOutcomes.length > 0 && (

  <div className="brief-section">

    <h3>Client Response Results</h3>

    {clientResponseOutcomes.map((outcome, index) => (

      <div className="brief-item" key={index}>

        <h4>{outcome.question}</h4>

        <p><strong>Client's answer:</strong> {outcome.answer}</p>

        <p>
          <strong>Status:</strong>{" "}
          {outcome.status.replaceAll("_", " ").toUpperCase()}
        </p>

        <p>{outcome.explanation}</p>

        {outcome.updated_requirement && (
          <p>
            <strong>Updated requirement:</strong>{" "}
            {outcome.updated_requirement.text}
          </p>
        )}

      </div>

    ))}

  </div>

)}
                </details>

                {/* ACCEPTANCE CRITERIA GENERATION */}
                <details className="round3-feature-panel">
                  <summary className="round3-feature-summary">
  <div>
    <span className="step-label">ROUND 3 FEATURE</span>
    <h3>Acceptance Criteria Generation</h3>
    <p>
      Generate measurable completion criteria for confirmed requirements.
    </p>
  </div>

  <div className="round3-expand-cue">
    <span>＋ Click to expand</span>
    <span className="scope-toggle-icon">+</span>
  </div>
</summary>
<div className="action-panel">
  <div>
    <span className="step-label">ROUND 3 FEATURE</span>
    <h3>Generate Acceptance Criteria</h3>
    <p>
      Generate measurable and testable completion
      criteria for your confirmed project requirements.
    </p>
  </div>

  <button
    className="primary-button"
    onClick={generateAcceptanceCriteria}
    disabled={acceptanceCriteriaLoading}
  >
    {acceptanceCriteriaLoading
      ? "Generating criteria..."
      : "Generate Acceptance Criteria"}
  </button>
</div>

{acceptanceCriteriaError && (
  <div className="error-message">
    {acceptanceCriteriaError}
  </div>
)}

{acceptanceCriteria.length > 0 && (
  <div className="brief-section">
    <h3>Generated Acceptance Criteria</h3>

    {acceptanceCriteria.map((item, index) => (
      <div className="brief-item" key={index}>
        <h4>{item.requirement}</h4>

        <p>
          <strong>Acceptance Criterion:</strong>{" "}
          {item.criterion}
        </p>

        <p>
          <strong>Verification Method:</strong>{" "}
          {item.verification_method}
        </p>

        <p>
          <strong>Evidence:</strong> "{item.evidence}"
        </p>
      </div>
    ))}
  </div>
)}
                </details>


                {/* FINAL EXPORT PANEL */}

                <div className="action-panel">

                  <div>
                    <span className="step-label">READY TO FINALISE?</span>

                    <h3>Your project brief is ready.</h3>

                    <p>
                      Your edits across all four steps will be included
                      in the exported document.
                    </p>
                  </div>


                  <div className="action-buttons">

                    <button
                      className="secondary-button"
                      onClick={copyBrief}
                    >
                      {copied ? "✓ Copied!" : "Copy brief"}
                    </button>

                    <button
                      className="primary-button"
                      onClick={downloadBrief}
                    >
                      Download brief ↓
                    </button>

                  </div>

                </div>


                <button
                  className="restart-analysis"
                  onClick={startNewBrief}
                >
                  + Start another project analysis
                </button>

              </div>

            )}


           
                       {/* ========================================
    BOTTOM NAVIGATION
======================================== */}

<div className="wizard-navigation">

  <button
    type="button"
    className="wizard-back-button"
    onClick={() => goToStep(activeStep - 1)}
    disabled={activeStep === 0}
  >
    ← Back
  </button>

  <span className="wizard-page-indicator">
    STEP {activeStep + 1} OF 4
  </span>

  {activeStep < 3 ? (

    <button
      type="button"
      className="wizard-next-button"
      onClick={() => goToStep(activeStep + 1)}
    >
      Continue
      <span>→</span>
    </button>

  ) : (

    <button
      type="button"
      className="wizard-next-button"
      onClick={downloadBrief}
    >
      Download brief
      <span>↓</span>
    </button>

  )}

</div>


{/* ========================================
    SCOPE CHANGE DETECTION
======================================== */}

{activeStep === 3 && (

  <details className="scope-change-panel">

    <summary className="scope-change-summary">
  <div>
    <span className="step-label">ROUND 3 FEATURE</span>
    <h2>Scope Change Detection</h2>
    <p>
      Compare updated client requests and review project scope changes.
    </p>
  </div>

  <div className="round3-expand-cue">
    <span>＋ Click to expand</span>
    <span className="scope-toggle-icon">+</span>
  </div>
</summary>

    <section className="scope-change-section">
      <div className="scope-section-header">
        <span className="step-label">ROUND 3 FEATURE</span>

        <h2>Scope Change Detection</h2>

        <p>
          Compare an updated client request with your original
          project brief to identify added, modified, removed,
          and unchanged requirements.
        </p>
      </div>


    {/* UPDATED REQUEST INPUT */}

    <div className="scope-input-card">

      <label htmlFor="updated-request">
        Updated client request
      </label>

      <textarea
        id="updated-request"
        value={updatedRequest}
        onChange={(e) => setUpdatedRequest(e.target.value)}
        placeholder="Paste the updated project requirements here..."
        rows={7}
        maxLength={12000}
        disabled={scopeLoading}
      />

      <div className="scope-input-footer">

        <span>
          {updatedRequest.length}/12,000 characters
        </span>

        <button
          type="button"
          className="primary-button"
          onClick={compareScopeChanges}
          disabled={scopeLoading}
        >
          {scopeLoading
            ? "Comparing changes..."
            : "Compare Changes"}
        </button>

      </div>

    </div>


    {scopeError && (
      <div className="scope-error">
        {scopeError}
      </div>
    )}


    {/* SCOPE COMPARISON RESULTS */}

    {scopeAnalysis && (

      <>

        <div className="scope-results">

          <h3>Scope Comparison Results</h3>

          {[
            {
              key: "added",
              title: "Added Requirements",
            },
            {
              key: "modified",
              title: "Modified Requirements",
            },
            {
              key: "explicitly_removed",
              title: "Explicitly Removed Requirements",
            },
            {
              key: "unchanged",
              title: "Unchanged Requirements",
            },
            {
  key: "not_addressed",
  title: "Not Addressed Requirements",
},
          ].map((category) => {

            const items = scopeAnalysis[category.key] || [];

            return (

              <div
                className="scope-category"
                key={category.key}
              >

                <div className="scope-category-heading">
                  <h4>{category.title}</h4>
                  <span>{items.length}</span>
                </div>

                {items.length === 0 ? (

                  <p className="scope-empty">
                    No requirements identified in this category.
                  </p>

                ) : (

                  items.map((item, index) => (

                    <div
                      className="scope-item"
                      key={index}
                    >

                      <div className="scope-correction-controls">

                        <p>
                          <strong>AI classification:</strong>{" "}
                          {category.title}
                        </p>

                        <label
                          htmlFor={`scope-correction-${category.key}-${index}`}
                        >
                          Correct classification
                        </label>

                        <select
                          id={`scope-correction-${category.key}-${index}`}
                          value={
                            scopeCorrections[
                              `${category.key}-${index}`
                            ]?.category ?? category.key
                          }
                          onChange={(e) =>
                            updateScopeCorrection(
                              category.key,
                              index,
                              "category",
                              e.target.value
                            )
                          }
                        >
                          <option value="added">Added</option>
                          <option value="modified">Modified</option>
                          <option value="explicitly_removed">
                            Explicitly Removed
                          </option>
                          <option value="unchanged">
                            Unchanged
                          </option>
                          <option value="not_addressed">
  Not Addressed
</option>
                        </select>

                        <label className="scope-incorrect-label">

                          <input
                            type="checkbox"
                            checked={
                              scopeCorrections[
                                `${category.key}-${index}`
                              ]?.incorrect ?? false
                            }
                            onChange={(e) =>
                              updateScopeCorrection(
                                category.key,
                                index,
                                "incorrect",
                                e.target.checked
                              )
                            }
                          />

                          Mark this finding as incorrect

                        </label>

                      </div>


                      {item.original_requirement && (
                        <div>
                          <strong>Original requirement</strong>
                          <p>{item.original_requirement}</p>
                        </div>
                      )}

                      {item.updated_requirement && (
                        <div>
                          <strong>Updated requirement</strong>
                          <p>{item.updated_requirement}</p>
                        </div>
                      )}

                      {item.explanation && (
                        <div>
                          <strong>Explanation</strong>
                          <p>{item.explanation}</p>
                        </div>
                      )}

                      {item.original_evidence?.length > 0 && (
                        <div>
                          <strong>Original evidence</strong>

                          {item.original_evidence.map(
                            (evidence, evidenceIndex) => (
                              <blockquote key={evidenceIndex}>
                                {evidence}
                              </blockquote>
                            )
                          )}
                        </div>
                      )}

                      {item.updated_evidence?.length > 0 && (
                        <div>
                          <strong>Updated evidence</strong>

                          {item.updated_evidence.map(
                            (evidence, evidenceIndex) => (
                              <blockquote key={evidenceIndex}>
                                {evidence}
                              </blockquote>
                            )
                          )}
                        </div>
                      )}

                    </div>

                  ))

                )}

              </div>

            );

          })}

        </div>


        {/* MANUAL SCOPE CHANGE ENTRY */}

        <div className="manual-scope-section">

          <h3>Missing a Scope Change?</h3>

          <p>
            Add any changes that were not identified by the AI analysis.
          </p>

          <div className="manual-scope-form">

            <label>Change Category</label>

            <select
              value={manualChangeForm.category}
              onChange={(e) =>
                setManualChangeForm((previous) => ({
                  ...previous,
                  category: e.target.value,
                }))
              }
            >
              <option value="added">Added Requirement</option>
              <option value="modified">Modified Requirement</option>
              <option value="explicitly_removed">
                Explicitly Removed
              </option>
              <option value="unchanged">Unchanged Requirement</option>
            </select>

            <label>Original Requirement</label>

            <textarea
              value={manualChangeForm.original_requirement}
              onChange={(e) =>
                setManualChangeForm((previous) => ({
                  ...previous,
                  original_requirement: e.target.value,
                }))
              }
              placeholder="Enter the original requirement (if applicable)..."
            />

            <label>Updated Requirement</label>

            <textarea
              value={manualChangeForm.updated_requirement}
              onChange={(e) =>
                setManualChangeForm((previous) => ({
                  ...previous,
                  updated_requirement: e.target.value,
                }))
              }
              placeholder="Enter the updated requirement..."
            />

            <label>Explanation</label>

            <textarea
              value={manualChangeForm.explanation}
              onChange={(e) =>
                setManualChangeForm((previous) => ({
                  ...previous,
                  explanation: e.target.value,
                }))
              }
              placeholder="Explain why this change belongs in the selected category..."
            />

            <button
              type="button"
              className="primary-button"
              onClick={addManualScopeChange}
            >
              Add Missing Change
            </button>

          </div>


          {manualScopeChanges.length > 0 && (

            <div className="manual-scope-results">

              <h4>Your Manually Added Changes</h4>

              {manualScopeChanges.map((item) => (

                <div className="scope-item" key={item.id}>

                  <strong>
                    {item.category.replace("_", " ").toUpperCase()}
                  </strong>

                  {item.original_requirement && (
                    <p>
                      <strong>Original:</strong>{" "}
                      {item.original_requirement}
                    </p>
                  )}

                  <p>
                    <strong>Updated:</strong>{" "}
                    {item.updated_requirement}
                  </p>

                  <p>
                    <strong>Explanation:</strong>{" "}
                    {item.explanation}
                  </p>

                  <span>User-added</span>

                  <button
                    type="button"
                    onClick={() =>
                      setManualScopeChanges((previous) =>
                        previous.filter(
                          (change) => change.id !== item.id
                        )
                      )
                    }
                  >
                    Remove
                  </button>

                </div>

              ))}

            </div>

          )}

        </div>


        {/* REVIEWED SCOPE REPORT ACTIONS */}

        <div className="scope-review-actions">

          <button
            type="button"
            onClick={generateReviewedScopeReport}
            disabled={reviewLoading}
          >
            {reviewLoading
              ? "Generating Reviewed Report..."
              : "Generate Reviewed Scope Report"}
          </button>

          {reviewError && (
            <p className="error-message">
              {reviewError}
            </p>
          )}

          {reviewedReport && (

            <button
              type="button"
              onClick={analyzeScopeImpact}
              disabled={impactLoading}
            >
              {impactLoading
                ? "Analyzing Impact..."
                : "Analyze Scope Impact"}
            </button>

          )}

          {impactError && (
            <p className="error-message">
              {impactError}
            </p>
          )}

        </div>


        {/* REVIEWED SCOPE REPORT DISPLAY */}
{/* REVIEWED SCOPE REPORT + SCOPE IMPACT ANALYSIS */}

{(reviewedReport || impactAnalysis) && (

  <div className="scope-output-grid">

    {/* REVIEWED SCOPE REPORT */}

    {reviewedReport && (

      <details className="scope-output-card">

        <summary className="scope-output-summary">

          <div>
            <span className="step-label">REVIEWED RESULT</span>

            <h3>Generated Scope Change Report</h3>

            <p>
              Your corrected scope analysis, including your manual changes.
            </p>
          </div>

          <div className="round3-expand-cue">
            <span>＋ Click to expand</span>
            <span className="scope-toggle-icon">+</span>
          </div>

        </summary>


        <div className="scope-output-content">

          <div className="reviewed-category">
            <h4>
              Added Requirements ({reviewedReport.reviewed_added.length})
            </h4>

            {renderReviewedItems(reviewedReport.reviewed_added)}
          </div>


          <div className="reviewed-category">
            <h4>
              Modified Requirements ({reviewedReport.reviewed_modified.length})
            </h4>

            {renderReviewedItems(reviewedReport.reviewed_modified)}
          </div>


          <div className="reviewed-category">
            <h4>
              Explicitly Removed (
              {reviewedReport.reviewed_explicitly_removed.length}
              )
            </h4>

            {renderReviewedItems(
              reviewedReport.reviewed_explicitly_removed
            )}
          </div>


          <div className="reviewed-category">
            <h4>
              Unchanged Requirements (
              {reviewedReport.reviewed_unchanged.length}
              )
            </h4>

            {renderReviewedItems(
              reviewedReport.reviewed_unchanged
            )}
          </div>


          <div className="reviewed-category rejected-category">
            <h4>
              Rejected AI Findings (
              {reviewedReport.rejected_findings.length}
              )
            </h4>

            {renderReviewedItems(
              reviewedReport.rejected_findings
            )}
          </div>

        </div>

      </details>

    )}


    {/* SCOPE IMPACT ANALYSIS */}

    {impactAnalysis && (

      <details className="scope-output-card">

        <summary className="scope-output-summary">

          <div>
            <span className="step-label">IMPACT ASSESSMENT</span>

            <h3>Scope Impact Analysis</h3>

            <p>
              Assessment of how the reviewed changes affect the project.
            </p>
          </div>

          <div className="round3-expand-cue">
            <span>＋ Click to expand</span>
            <span className="scope-toggle-icon">+</span>
          </div>

        </summary>


        <div className="scope-output-content">

          {[
            ["Budget", impactAnalysis.budget_impact],
            ["Timeline", impactAnalysis.timeline_impact],
            ["Complexity", impactAnalysis.complexity_impact],
            ["Resources", impactAnalysis.resource_impact],
          ].map(([title, impact]) => (

            <article
              className="scope-impact-card"
              key={title}
            >

              <div className="scope-impact-heading">

                <h4>{title} Impact</h4>

                <span
                  className={`impact-level ${impact.impact_level}`}
                >
                  {impact.impact_level}
                </span>

              </div>


              <p>{impact.assessment}</p>


              {impact.affected_changes?.length > 0 && (

                <div>
                  <strong>Affected Changes</strong>

                  <ul>
                    {impact.affected_changes.map(
                      (change, index) => (
                        <li key={index}>{change}</li>
                      )
                    )}
                  </ul>
                </div>

              )}


              {impact.evidence?.length > 0 && (

                <div>
                  <strong>Evidence</strong>

                  <ul>
                    {impact.evidence.map(
                      (evidence, index) => (
                        <li key={index}>{evidence}</li>
                      )
                    )}
                  </ul>
                </div>

              )}

            </article>

          ))}

        </div>

      </details>

    )}

  </div>

)}
        {/* UPDATED PROJECT BRIEF */}

<section className="updated-brief-section">

  <h3>Generate Updated Project Brief</h3>

  <p>
    Generate a revised project brief using the updated client request
    and your reviewed scope changes.
  </p>

  <button
    type="button"
    onClick={generateUpdatedBrief}
    disabled={updatedBriefLoading}
  >
    {updatedBriefLoading
      ? "Generating Updated Brief..."
      : "Generate Updated Brief"}
  </button>

  {updatedBriefError && (
    <p className="error-message">
      {updatedBriefError}
    </p>
  )}

  {updatedBriefResult && (

    <div className="updated-brief-results">

      <h3>Updated Project Brief</h3>

      <div className="scope-impact-card">

        <h4>Original Brief</h4>

        <p>
          {updatedBriefResult.original_brief.project_title}
        </p>

        <p>
          {updatedBriefResult.original_brief.summary}
        </p>

      </div>

      <div className="scope-impact-card">

        <h4>Revised Brief</h4>

        <p>
          {updatedBriefResult.updated_brief.project_title}
        </p>

        <p>
          {updatedBriefResult.updated_brief.summary}
        </p>

      </div>

      <div className="scope-impact-card">

        <h4>Updated Confirmed Requirements</h4>

        <ul>
          {updatedBriefResult.updated_brief.confirmed_requirements.map(
            (item, index) => (
              <li key={index}>
                {item.text}
              </li>
            )
          )}
        </ul>

      </div>

      <div className="scope-impact-card">

        <h4>Updated Deliverables</h4>

        <ul>
  {updatedBriefResult.updated_brief.deliverables_checklist.map(
    (item, index) => (
      <li key={index}>
        <strong>{item.title}</strong>

        <p>{item.description}</p>

        <small>
          {item.classification === "explicitly_requested"
            ? "Explicitly requested"
            : "AI suggestion"}
        </small>
      </li>
    )
  )}
</ul>

      </div>

    </div>

  )}

</section>

      </>

    )}

  
    </section>

  </details>

)}

        </section>
      )}

      {/* FOOTER */}
      <footer className="footer">

        <div className="footer-inner">

          <div className="footer-brand">
            <span className="brand-mark">B</span>
            <span>BriefReady</span>
          </div>

          <p>Clear requirements. Better projects.</p>

          <span>© 2026 BriefReady</span>

        </div>

      </footer>

    </main>
    </div>
  )
}
// ========================================
// PAGE HEADING
// ========================================

function PageHeading({ eyebrow, title, description }) {
  return (
    <div className="wizard-page-heading">

      <span className="step-label">
        {eyebrow}
      </span>

      <h2>{title}</h2>

      <p>{description}</p>

    </div>
  );
}


// ========================================
// REUSABLE INPUT FIELD
// ========================================

function Field({
  label,
  value,
  onChange,
  multiline = false,
  select = false,
  options = [],
  hint,
}) {
  return (
    <div className="field-group">

      <label>{label}</label>

      {select ? (

        <select
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
        >
          {options.map((option) => (
            <option value={option} key={option}>
              {option.charAt(0).toUpperCase() + option.slice(1)}
            </option>
          ))}
        </select>

      ) : multiline ? (

        <textarea
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
          rows={3}
        />

      ) : (

        <input
          value={value || ""}
          onChange={(e) => onChange(e.target.value)}
        />

      )}

      {hint && (
        <span className="field-hint">
          {hint}
        </span>
      )}

    </div>
  );
}


// ========================================
// GET ITEM HEADING
// ========================================

function getItemHeading(field, item) {
 const headingFields = {
    business_objectives: "text",
    confirmed_requirements: "text",
    unclear_wording: "phrase",
    missing_information: "topic",
    pending_decisions: "topic",
    contradictions: "requirement_1",
    deliverables_checklist: "title",
    feasibility_risks: "risk",
    optional_recommendations: "title",
    client_questions: "question",
};

  return item[headingFields[field]] || "Untitled item";
}


// ========================================
// COMPACT EDITABLE ITEM CARD
// ========================================

function BriefItemCard({
  item,
  index,
  field,
  title,
  render,
  updateItem,
}) {
  const [expanded, setExpanded] = useState(false);

  const priority = String(
    item.priority || "medium"
  ).toLowerCase();

  return (
    <div className="brief-item">

      <div className="item-card-top">

        <div className="item-card-heading">

          <span className="item-index">
            {String(index + 1).padStart(2, "0")}
          </span>

          <div className="item-main-text">

            <p className="item-title">
              {getItemHeading(field, item)}
            </p>

            <span className="item-category">
              {title} #{index + 1}
            </span>

          </div>

        </div>


        {item.priority && (

          <span className={`priority-badge priority-${priority}`}>
            {priority.charAt(0).toUpperCase() + priority.slice(1)}
          </span>

        )}

      </div>


      <button
        type="button"
        className="item-details-toggle"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
      >

        <span>
          {expanded ? "Hide details" : "View / edit details"}
        </span>

        <span className="item-details-arrow">
          {expanded ? "−" : "+"}
        </span>

      </button>


      {expanded && (

        <div className="item-content">

          {render(item, index, (key, value) =>
            updateItem(field, index, key, value)
          )}

        </div>

      )}

    </div>
  );
}


// ========================================
// REUSABLE ANALYSIS SECTION
// ========================================

function BriefSection({
  number,
  title,
  subtitle,
  count,
  color,
  items,
  render,
  updateItem,
  field,
}) {
  const [open, setOpen] = useState(false);

  return (
    <section
      className={`brief-section ${color} ${open ? "is-open" : ""}`}
    >

      <button
        type="button"
        className="brief-section-heading"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >

        <div className="section-title-group">

          <span className="section-number">
            {number}
          </span>

          <div>

            <h3>{title}</h3>

            <p>{subtitle}</p>

          </div>

        </div>


        <div className="section-heading-right">

          <span className="section-count">
            {count} {count === 1 ? "item" : "items"}
          </span>

          <span className={`expand-indicator ${open ? "expanded" : ""}`}>
            +
          </span>

        </div>

      </button>


      {open && (

        <div className="brief-section-content">

          {items.length === 0 ? (

            <div className="empty-state">

              <span>✓</span>

              <div>
                <strong>Nothing to clarify here.</strong>

                <p>
                  No items were identified in this category.
                </p>
              </div>

            </div>

          ) : (

            <div className="brief-items">

              {items.map((item, index) => (

                <BriefItemCard
                  key={index}
                  item={item}
                  index={index}
                  field={field}
                  title={title}
                  render={render}
                  updateItem={updateItem}
                />

              ))}

            </div>

          )}

        </div>

      )}

    </section>
  );
}


export default App;