
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

const TOKEN_KEY = "rfh-access-token";

// Authentication token helpers
export function getAccessToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

function saveAccessToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token);
}

export function clearAccessToken() {
  sessionStorage.removeItem(TOKEN_KEY);
}

// Common API request handler
async function apiRequest(endpoint, options = {}) {
  const token = getAccessToken();
  const isFormData = options.body instanceof FormData;

  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...options.headers,
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response;

  try {
    response = await fetch(`${API_BASE_URL}${endpoint}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "Unable to connect to the server. Please try again later."
    );
  }

  let data;

  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an invalid response.");
  }

  if (response.status === 401) {
    clearAccessToken();
  }

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Something went wrong. Please try again."
    );
  }

  return data;
}

// Register a new account
export async function registerUser(userData) {
  const data = await apiRequest("/api/auth/register", {
    method: "POST",
    body: JSON.stringify(userData),
  });

  saveAccessToken(data.access_token);
  return data;
}

// Log in
export async function loginUser(credentials) {
  const data = await apiRequest("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  });

  saveAccessToken(data.access_token);
  return data;
}

// Get the currently logged-in user
export function getCurrentUser() {
  return apiRequest("/api/auth/me");
}

// Update the authenticated student's profile
export function updateProfile(profileData) {
  if (
    !profileData ||
    typeof profileData !== "object" ||
    Array.isArray(profileData)
  ) {
    throw new Error("Please provide valid profile details.");
  }

  return apiRequest("/api/auth/me", {
    method: "PUT",
    body: JSON.stringify(profileData),
  });
}

// Log out
export function logoutUser() {
  clearAccessToken();
}

// Career Discovery
export function discoverCareers({ interests, skills }) {
  return apiRequest("/api/career/discover", {
    method: "POST",
    body: JSON.stringify({
      interests: interests
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
      skills: skills
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
    }),
  });
}

// Dashboard
export function getDashboard() {
  return apiRequest("/api/dashboard/me");
}

// ==========================================
// RESUME-BASED AI INTERVIEW
// ==========================================

// Start an interview by uploading a PDF resume
export function startInterview(resume) {
  if (!resume) {
    throw new Error("Please select your resume PDF.");
  }

  if (!resume.name?.toLowerCase().endsWith(".pdf")) {
    throw new Error("Only PDF resume files are supported.");
  }

  if (resume.size === 0) {
    throw new Error("The selected resume file is empty.");
  }

  if (resume.size > 5 * 1024 * 1024) {
    throw new Error("Resume file must be 5 MB or smaller.");
  }

  const formData = new FormData();
  formData.append("resume", resume);

  return apiRequest("/api/interview/start", {
    method: "POST",
    body: formData,
  });
}

// Submit an interview answer
export function submitInterviewAnswer({ interviewId, answer }) {
  return apiRequest("/api/interview/answer", {
    method: "POST",
    body: JSON.stringify({
      interview_id: interviewId,
      answer,
    }),
  });
}

// Confirm that the candidate wants to move to the next round
export function confirmInterviewRound({ interviewId, nextRound }) {
  if (!interviewId) {
    throw new Error("An interview ID is required.");
  }

  if (!Number.isInteger(nextRound) || nextRound < 2 || nextRound > 3) {
    throw new Error("A valid next interview round is required.");
  }

  return apiRequest("/api/interview/confirm-round", {
    method: "POST",
    body: JSON.stringify({
      interview_id: interviewId,
      next_round: nextRound,
    }),
  });
}

// Get interview feedback
export function getInterviewFeedback(interviewId) {
  return apiRequest("/api/interview/feedback", {
    method: "POST",
    body: JSON.stringify({
      interview_id: interviewId,
    }),
  });
}

// Shared helper for uploading interview audio
async function requestInterviewTranscription(audioBlob) {
  if (!audioBlob || audioBlob.size === 0) {
    throw new Error(
      "Your recording is empty. Please record your answer again."
    );
  }

  const formData = new FormData();

  const extension = audioBlob.type.includes("mp4") ? "mp4" : "webm";

  formData.append(
    "audio",
    audioBlob,
    `interview-recording.${extension}`
  );

  const data = await apiRequest("/api/interview/transcribe", {
    method: "POST",
    body: formData,
  });

  if (typeof data.text !== "string" || !data.text.trim()) {
    throw new Error(
      "No speech was detected. Please try recording your answer again."
    );
  }

  return data;
}

// Existing transcription function
export async function transcribeInterviewAudio(audioBlob) {
  const data = await requestInterviewTranscription(audioBlob);
  return data.text;
}

// Transcription with speaking-pattern data
export async function transcribeInterviewAudioWithAnalysis(audioBlob) {
  const data = await requestInterviewTranscription(audioBlob);

  if (
    typeof data.duration !== "number" ||
    !Number.isFinite(data.duration) ||
    data.duration <= 0
  ) {
    throw new Error(
      "The server did not return a valid recording duration."
    );
  }

  if (
    !Array.isArray(data.words) ||
    data.words.some(
      (word) =>
        !word ||
        typeof word.word !== "string" ||
        typeof word.start !== "number" ||
        typeof word.end !== "number" ||
        !Number.isFinite(word.start) ||
        !Number.isFinite(word.end) ||
        word.start < 0 ||
        word.end < word.start
    )
  ) {
    throw new Error(
      "The server returned invalid word-timing information."
    );
  }

  return {
    text: data.text,
    duration: data.duration,
    words: data.words,
  };
}

// ==========================================
// RESUME ANALYSIS
// ==========================================

export async function analyzeResume({ resume, targetRole }) {
  if (!resume) {
    throw new Error("Please select a resume PDF.");
  }

  if (!resume.name.toLowerCase().endsWith(".pdf")) {
    throw new Error("Only PDF resume files are supported.");
  }

  if (resume.size === 0) {
    throw new Error("The selected resume file is empty.");
  }

  if (resume.size > 5 * 1024 * 1024) {
    throw new Error("Resume file must be 5 MB or smaller.");
  }

  if (!targetRole || targetRole.trim().length < 2) {
    throw new Error("Please enter a valid target job role.");
  }

  const formData = new FormData();
  formData.append("resume", resume);
  formData.append("target_role", targetRole.trim());

  return apiRequest("/api/resume/analyze", {
    method: "POST",
    body: formData,
  });
}


// ==========================================
// AI CAREER ASSISTANT
// ==========================================

// Get all saved conversations
export function getChatConversations() {
  return apiRequest("/api/chat/conversations");
}

// Create a new conversation
export function createChatConversation() {
  return apiRequest("/api/chat/conversations", {
    method: "POST",
  });
}

// Get messages from one selected conversation
export function getChatHistory(conversationId) {
  if (!conversationId) {
    throw new Error("A conversation ID is required to load chat history.");
  }

  return apiRequest(
    `/api/chat/conversations/${encodeURIComponent(conversationId)}/history`
  );
}

// Send a message inside a conversation.
// If no conversation ID exists, create a conversation first.
export async function sendChatMessage(conversationId, message) {
  if (typeof message !== "string" || !message.trim()) {
    throw new Error("Please enter a message.");
  }

  let activeConversationId = conversationId;

  // Create a conversation when the user starts a new chat.
  if (!activeConversationId) {
    const conversation = await createChatConversation();
    activeConversationId = conversation.id;
  }

  if (!activeConversationId) {
    throw new Error("The server did not return a conversation ID.");
  }

  const result = await apiRequest(
    `/api/chat/conversations/${encodeURIComponent(activeConversationId)}/message`,
    {
      method: "POST",
      body: JSON.stringify({
        message: message.trim(),
      }),
    }
  );

  return {
    ...result,
    conversation_id: result.conversation_id || activeConversationId,
  };
}

// ==========================================
// CAREER ROADMAP PROGRESS
// ==========================================

// Get saved roadmap progress
export function getCareerRoadmapProgress(careerId) {
  if (!careerId || typeof careerId !== "string" || !careerId.trim()) {
    throw new Error("A valid career ID is required.");
  }

  return apiRequest(
    `/api/career/roadmap/${encodeURIComponent(careerId.trim())}/progress`
  );
}

// Save completed roadmap topics
export function saveCareerRoadmapProgress({ careerId, completedTopics }) {
  if (!careerId || typeof careerId !== "string" || !careerId.trim()) {
    throw new Error("A valid career ID is required.");
  }

  if (!Array.isArray(completedTopics)) {
    throw new Error("Completed roadmap topics must be a list.");
  }

  return apiRequest(
    `/api/career/roadmap/${encodeURIComponent(careerId.trim())}/progress`,
    {
      method: "PUT",
      body: JSON.stringify({
        completed_topics: completedTopics,
      }),
    }
  );
}

// ==========================================
// LEARNING ACADEMY
// ==========================================

// Generate a career-specific learning roadmap
export function generateCareerRoadmap({
  careerName,
  country = null,
}) {
  const normalizedCareerName = careerName?.trim();

  if (!normalizedCareerName) {
    throw new Error("Please enter a career name.");
  }

  if (country !== null && typeof country !== "string") {
    throw new Error("Country must be provided as text.");
  }

  return apiRequest("/api/career/roadmap/generate", {
    method: "POST",
    body: JSON.stringify({
      career_query: normalizedCareerName,
      country: country?.trim() || null,
    }),
  });
}

// Generate a new AI course
export function generateCourse(courseName) {
  const normalizedName = courseName?.trim();

  if (!normalizedName) {
    throw new Error("Please enter a course name or topic.");
  }

  return apiRequest("/api/courses/generate", {
    method: "POST",
    body: JSON.stringify({
      course_name: normalizedName,
    }),
  });
}

// Get all courses belonging to the authenticated user
export function getMyCourses() {
  return apiRequest("/api/courses/");
}

// Get one course
export function getCourse(courseId) {
  if (!courseId) {
    throw new Error("A course ID is required.");
  }

  return apiRequest(
    `/api/courses/${encodeURIComponent(courseId)}`
  );
}

// Mark a lesson as completed
export function completeCourseLesson({ courseId, lessonNumber }) {
  if (!courseId) {
    throw new Error("A course ID is required.");
  }

  if (!Number.isInteger(lessonNumber) || lessonNumber < 1) {
    throw new Error("A valid lesson number is required.");
  }

  return apiRequest(
    `/api/courses/${encodeURIComponent(courseId)}/lessons/${lessonNumber}/complete`,
    {
      method: "POST",
    }
  );
}

// Get or generate the final course quiz
export function getCourseQuiz(courseId) {
  if (!courseId) {
    throw new Error("A course ID is required.");
  }

  return apiRequest(
    `/api/courses/${encodeURIComponent(courseId)}/quiz`,
    {
      method: "POST",
    }
  );
}

// Submit quiz answers
export function submitCourseQuiz({ courseId, answers }) {
  if (!courseId) {
    throw new Error("A course ID is required.");
  }

  if (
    !answers ||
    typeof answers !== "object" ||
    Array.isArray(answers)
  ) {
    throw new Error("Please provide your quiz answers.");
  }

  return apiRequest(
    `/api/courses/${encodeURIComponent(courseId)}/quiz/submit`,
    {
      method: "POST",
      body: JSON.stringify({ answers }),
    }
  );
}
