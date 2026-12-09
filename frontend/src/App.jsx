import './App.css'
import CareerRoadmap from './components/CareerRoadmap'
import { useEffect, useRef, useState } from 'react'
import interviewerIdleAvatar from './assets/ai-interviewer-idle.png'
import interviewerSpeakingAvatar from './assets/ai-interviewer-speaking.gif'


import {

  discoverCareers,

  startInterview,

  confirmInterviewRound,

  submitInterviewAnswer,

  getInterviewFeedback,

  transcribeInterviewAudioWithAnalysis,

  getDashboard,
  registerUser,
  loginUser,
  getCurrentUser,
  logoutUser,
  getAccessToken,
  analyzeResume,
  sendChatMessage,
  getChatHistory,
  getChatConversations,
  generateCourse,
  getMyCourses,
  getCourse,
  completeCourseLesson,
  getCourseQuiz,
  submitCourseQuiz,
  updateProfile,

} from './lib/api'



const navigation = [

  { name: 'Dashboard', icon: '▦' },

  { name: 'Career Discovery', icon: '◎' },

  { name: 'Career Roadmap', icon: '⌘' },

  { name: 'AI Interview', icon: '◉' },

  { name: 'Resume Analysis', icon: '▤' },

  { name: 'AI Career Assistant', icon: '✧' },

  { name: 'Learning Academy', icon: '▣' },

]



// Count common spoken fillers using whole-word / whole-phrase matches.

// These are indicators, not a definitive measure of communication quality.

const careerTitleById = {
  'software-developer': 'Software Developer',
  'backend-developer': 'Backend Developer',
  'frontend-developer': 'Frontend Developer',
  'data-analyst': 'Data Analyst',
  'machine-learning-engineer': 'Machine Learning Engineer',
}

function formatCareerTitle(career) {
  if (career?.title || career?.name) return career.title || career.name

  const careerId = career?.career_id
  if (!careerId) return 'Career path'

  return careerTitleById[careerId] ||
    careerId
      .split('-')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join(' ')
}


// Count common spoken fillers using whole-word / whole-phrase matches.
// These are indicators, not a definitive measure of communication quality.
function analyzeFillerWords(transcripts) {
  const combinedText = transcripts.join(' ').toLowerCase()



  const patterns = [

    { label: 'Um', regex: /\bum+\b/g },

    { label: 'Uh', regex: /\buh+\b/g },

    { label: 'Er', regex: /\ber+\b/g },

    { label: 'Ah', regex: /\bah+\b/g },

    { label: 'Hmm', regex: /\bhmm+\b/g },

    { label: 'You know', regex: /\byou\s+know\b/g },

    { label: 'I mean', regex: /\bi\s+mean\b/g },

    { label: 'Basically', regex: /\bbasically\b/g },

    { label: 'Kind of', regex: /\bkind\s+of\b/g },

    { label: 'Sort of', regex: /\bsort\s+of\b/g },

  ]



  const breakdown = patterns

    .map(({ label, regex }) => ({

      label,

      count: [...combinedText.matchAll(regex)].length,

    }))

    .filter((item) => item.count > 0)



  return {

    total: breakdown.reduce((sum, item) => sum + item.count, 0),

    breakdown,

  }

}




// Render common Markdown returned by the AI as formatted React elements.
// Supports headings, bold text, paragraphs, lists, inline code, and tables.
function renderAssistantMarkdown(content, isDark) {
  const normalized = String(content || '')
    .replace(/<br\s*\/?\s*>/gi, '\n')
    .replace(/\r\n?/g, '\n')
    .trim()

  if (!normalized) return null

  function renderInline(text, keyPrefix) {
    const pattern = /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*]+\*)/g
    return text.split(pattern).map((part, index) => {
      const key = `${keyPrefix}-${index}`
      if ((part.startsWith('**') && part.endsWith('**')) || (part.startsWith('__') && part.endsWith('__'))) {
        return <strong key={key} className="font-semibold">{part.slice(2, -2)}</strong>
      }
      if (part.startsWith('`') && part.endsWith('`')) {
        return <code key={key} className={`rounded px-1.5 py-0.5 font-mono text-[0.9em] ${isDark ? 'bg-slate-700 text-blue-200' : 'bg-slate-100 text-blue-700'}`}>{part.slice(1, -1)}</code>
      }
      if (part.startsWith('*') && part.endsWith('*')) {
        return <em key={key}>{part.slice(1, -1)}</em>
      }
      return part
    })
  }

  function parseTableRow(line) {
    return line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((cell) => cell.trim())
  }

  const lines = normalized.split('\n')
  const blocks = []
  let index = 0

  while (index < lines.length) {
    const line = lines[index].trim()
    if (!line) { index += 1; continue }

    if (line.includes('|') && index + 1 < lines.length && /^\|?[\s:|-]+\|?$/.test(lines[index + 1].trim())) {
      const headers = parseTableRow(line)
      index += 2
      const rows = []
      while (index < lines.length && lines[index].trim().includes('|')) {
        rows.push(parseTableRow(lines[index]))
        index += 1
      }
      blocks.push(
        <div key={`table-${index}`} className="my-4 overflow-x-auto rounded-lg border border-slate-200 dark:border-slate-700">
          <table className="w-full border-collapse text-left text-sm">
            <thead className={isDark ? 'bg-slate-700/70' : 'bg-slate-100'}>
              <tr>{headers.map((header, cellIndex) => <th key={cellIndex} className="px-3 py-2 font-semibold">{renderInline(header.replace(/\*\*/g, ''), `th-${index}-${cellIndex}`)}</th>)}</tr>
            </thead>
            <tbody>{rows.map((row, rowIndex) => <tr key={rowIndex} className="border-t border-slate-200 dark:border-slate-700">{headers.map((_, cellIndex) => <td key={cellIndex} className="px-3 py-2 align-top">{renderInline(row[cellIndex] || '', `td-${index}-${rowIndex}-${cellIndex}`)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      )
      continue
    }

    const heading = line.match(/^(#{1,3})\s+(.+)$/)
    if (heading) {
      const level = heading[1].length
      const headingClass = level === 1 ? 'mb-3 mt-5 text-xl font-bold tracking-tight' : level === 2 ? 'mb-2 mt-4 text-lg font-semibold' : 'mb-2 mt-3 text-base font-semibold'
      blocks.push(<div key={`heading-${index}`} className={headingClass}>{renderInline(heading[2].replace(/\*\*/g, ''), `heading-${index}`)}</div>)
      index += 1
      continue
    }

    const listMatch = line.match(/^([-*+]|\d+[.)])\s+(.+)$/)
    if (listMatch) {
      const numbered = /^\d/.test(listMatch[1])
      const items = []
      while (index < lines.length) {
        const item = lines[index].trim().match(/^([-*+]|\d+[.)])\s+(.+)$/)
        if (!item || /^\d/.test(item[1]) !== numbered) break
        items.push(item[2])
        index += 1
      }
      const ListTag = numbered ? 'ol' : 'ul'
      blocks.push(<ListTag key={`list-${index}`} className={`my-2 space-y-1.5 pl-5 ${numbered ? 'list-decimal' : 'list-disc'}`}>{items.map((item, itemIndex) => <li key={itemIndex}>{renderInline(item, `list-${index}-${itemIndex}`)}</li>)}</ListTag>)
      continue
    }

    if (/^([-*_])\1{2,}$/.test(line)) { index += 1; continue }

    const paragraph = [line]
    index += 1
    while (index < lines.length) {
      const next = lines[index].trim()
      if (!next || /^#{1,3}\s/.test(next) || /^([-*+]|\d+[.)])\s+/.test(next) || (next.includes('|') && index + 1 < lines.length && /^\|?[\s:|-]+\|?$/.test(lines[index + 1].trim()))) break
      paragraph.push(next)
      index += 1
    }
    blocks.push(<p key={`paragraph-${index}`} className="my-2 leading-7">{renderInline(paragraph.join(' '), `paragraph-${index}`)}</p>)
  }

  return <div className="space-y-1">{blocks}</div>
}

function App() {

  const [activePage, setActivePage] = useState('Dashboard')

  // ReadyForHiring uses a dark-first visual system.
  const [theme, setTheme] = useState(
    () => localStorage.getItem('rfh-theme') || 'dark'
  )

  // Visitors see the public landing page before choosing login or registration.
  const [showAuthScreen, setShowAuthScreen] = useState(false)

  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false)

  // Account authentication
  const [currentUser, setCurrentUser] = useState(null)
  const [authLoading, setAuthLoading] = useState(true)
  const [authMode, setAuthMode] = useState('login')
  const [authSubmitting, setAuthSubmitting] = useState(false)
  const [authError, setAuthError] = useState('')

  // Student profile and account pages
  const [profileMenuOpen, setProfileMenuOpen] = useState(false)
  const [profileForm, setProfileForm] = useState({
    full_name: '',
    education: {
      education_level: '',
      qualification: '',
      stream: '',
      specialization: '',
      study_year: '',
      career_goal: '',
    },
  })
  const [profileSaving, setProfileSaving] = useState(false)
  const [profileError, setProfileError] = useState('')
  const [profileSuccess, setProfileSuccess] = useState('')
  const [profileCourses, setProfileCourses] = useState([])
  const [profileCoursesLoading, setProfileCoursesLoading] = useState(false)
  const [profileCoursesError, setProfileCoursesError] = useState('')
  const [certificateCourses, setCertificateCourses] = useState([])
  const [authForm, setAuthForm] = useState({
    full_name: '',
    email: '',
    password: '',
    education_level: 'Undergraduate',
    qualification: '',
    stream: '',
    specialization: '',
    study_year: '',
    career_goal: '',
  })


  // Dashboard
  const [dashboard, setDashboard] = useState(null)
  const [dashboardLoading, setDashboardLoading] = useState(false)
  const [dashboardError, setDashboardError] = useState('')
  const [dashboardRetry, setDashboardRetry] = useState(0)



  // Career Discovery

  const [interests, setInterests] = useState('')

  const [recommendations, setRecommendations] = useState([])
  const [selectedCareerRoadmap, setSelectedCareerRoadmap] = useState(null)

  const [careerLoading, setCareerLoading] = useState(false)

  const [careerError, setCareerError] = useState('')

  // Resume Analysis
  const [resumeFile, setResumeFile] = useState(null)
  const [resumeTargetRole, setResumeTargetRole] = useState('')
  const [resumeAnalysis, setResumeAnalysis] = useState(null)
  const [resumeLoading, setResumeLoading] = useState(false)
  const [resumeError, setResumeError] = useState('')

  // AI Career Assistant
  const [chatMessages, setChatMessages] = useState([])
  const [chatConversations, setChatConversations] = useState([])
  const [activeChatConversationId, setActiveChatConversationId] = useState(null)
  const [chatConversationLoading, setChatConversationLoading] = useState(false)
  const [chatInput, setChatInput] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [chatHistoryLoading, setChatHistoryLoading] = useState(false)
  const [chatError, setChatError] = useState('')

  const [isFloatingChatOpen, setIsFloatingChatOpen] = useState(false)

  // Learning Academy
  const [courseName, setCourseName] = useState('')
  const [myCourses, setMyCourses] = useState([])
  const [coursesLoading, setCoursesLoading] = useState(false)
  const [courseGenerating, setCourseGenerating] = useState(false)
  const [courseError, setCourseError] = useState('')
  const [selectedCourse, setSelectedCourse] = useState(null)
  const [courseLoading, setCourseLoading] = useState(false)
  const [lessonSaving, setLessonSaving] = useState(false)
  const [courseQuiz, setCourseQuiz] = useState(null)
  const [quizAnswers, setQuizAnswers] = useState({})
  const [quizSubmitting, setQuizSubmitting] = useState(false)
  const [quizResult, setQuizResult] = useState(null)
  const [academyView, setAcademyView] = useState('library')

  // Interview

  const [interviewStage, setInterviewStage] = useState('setup')

  const [interviewMode, setInterviewMode] = useState('text')

  const [interviewResume, setInterviewResume] = useState(null)

  const [interviewId, setInterviewId] = useState(null)

  const [roundNumber, setRoundNumber] = useState(1)

  const [totalQuestions, setTotalQuestions] = useState(0)

  const [completedRound, setCompletedRound] = useState(null)

  const [nextRound, setNextRound] = useState(null)

  const [roundCongratulation, setRoundCongratulation] = useState('')

  const [question, setQuestion] = useState(null)

  const [questionNumber, setQuestionNumber] = useState(1)

  const [answer, setAnswer] = useState('')

  const [interviewLoading, setInterviewLoading] = useState(false)

  // Prevent duplicate answer requests before React updates the loading state.
  const isSubmittingInterviewAnswerRef = useRef(false)

  const [interviewError, setInterviewError] = useState('')

  const [feedback, setFeedback] = useState(null)

  const [voiceTranscripts, setVoiceTranscripts] = useState([])

  const [voiceRecordingDurations, setVoiceRecordingDurations] = useState([])

  const [voiceWordTimings, setVoiceWordTimings] = useState([])



  // Voice Interview

  const [voiceEnabled, setVoiceEnabled] = useState(true)

  const [isInterviewerSpeaking, setIsInterviewerSpeaking] = useState(false)

  const [isRecording, setIsRecording] = useState(false)

  const [isStartingRecording, setIsStartingRecording] = useState(false)

  const [isTranscribing, setIsTranscribing] = useState(false)

  const [recordingSeconds, setRecordingSeconds] = useState(0)

  const [voiceError, setVoiceError] = useState('')



  const mediaRecorderRef = useRef(null)

  const isStartingVoiceRecordingRef = useRef(false)

  const microphoneStreamRef = useRef(null)

  const recordingChunksRef = useRef([])

  const recordingTimerRef = useRef(null)

  const recordingStartedAtRef = useRef(null)



  // Camera

  const [cameraStream, setCameraStream] = useState(null)

  const [cameraEnabled, setCameraEnabled] = useState(false)

  const [cameraError, setCameraError] = useState('')

  const videoRef = useRef(null)



  const isDark = theme === 'dark'



  useEffect(() => {

    localStorage.setItem('rfh-theme', theme)

  }, [theme])




  // Restore the signed-in account when the app opens.
  useEffect(() => {
    let cancelled = false

    async function restoreSession() {
      if (!getAccessToken()) {
        setAuthLoading(false)
        return
      }

      try {
        const profile = await getCurrentUser()
        if (!cancelled) {
          setCurrentUser(profile.user || profile.profile || profile)
        }
      } catch {
        logoutUser()
        if (!cancelled) setCurrentUser(null)
      } finally {
        if (!cancelled) setAuthLoading(false)
      }
    }

    restoreSession()

    return () => {
      cancelled = true
    }
  }, [])

  function updateAuthField(event) {
    const { name, value } = event.target
    setAuthForm((current) => ({ ...current, [name]: value }))
  }

  async function handleAuthSubmit(event) {
    event.preventDefault()
    setAuthError('')

    if (authMode === 'register') {
      if (authForm.full_name.trim().length < 2) {
        setAuthError('Please enter your full name.')
        return
      }
      if (!authForm.qualification.trim() || !authForm.stream.trim()) {
        setAuthError('Please enter your qualification and education stream.')
        return
      }
      if (authForm.password.length < 8) {
        setAuthError('Your password must contain at least 8 characters.')
        return
      }
    }

    setAuthSubmitting(true)
    try {
      let result

      if (authMode === 'register') {
        result = await registerUser({
          full_name: authForm.full_name.trim(),
          email: authForm.email.trim(),
          password: authForm.password,
          education: {
            education_level: authForm.education_level,
            qualification: authForm.qualification.trim(),
            stream: authForm.stream.trim(),
            specialization: authForm.specialization.trim() || null,
            study_year: authForm.study_year.trim() || null,
            career_goal: authForm.career_goal.trim() || null,
          },
        })
      } else {
        result = await loginUser({
          email: authForm.email.trim(),
          password: authForm.password,
        })
      }

      setCurrentUser(result.user || result.profile || result)
      setActivePage('Dashboard')
      setDashboardRetry((count) => count + 1)
      setAuthForm((current) => ({ ...current, password: '' }))
    } catch (error) {
      setAuthError(error.message || 'Authentication failed. Please try again.')
    } finally {
      setAuthSubmitting(false)
    }
  }

  function handleLogout() {
    stopVoiceRecording()
    stopCamera()
    if ('speechSynthesis' in window) window.speechSynthesis.cancel()
    logoutUser()
    setCurrentUser(null)
    setDashboard(null)
    setRecommendations([])
    setFeedback(null)
    setChatMessages([])
    setChatInput('')
    setChatError('')
    setMyCourses([])
    setSelectedCourse(null)
    setCourseQuiz(null)
    setQuizResult(null)
    setAcademyView('library')
    setActivePage('Dashboard')
    setAuthMode('login')
    setAuthError('')
    setSidebarOpen(false)
  }

  // Load dashboard data whenever the user opens the Dashboard page.
  useEffect(() => {
    if (activePage !== 'Dashboard') return

    let cancelled = false

    async function loadDashboard() {
      setDashboardLoading(true)
      setDashboardError('')

      try {
        const result = await getDashboard()
        if (!cancelled) setDashboard(result)
      } catch (error) {
        if (!cancelled) setDashboardError(error.message || 'Could not load dashboard data.')
      } finally {
        if (!cancelled) setDashboardLoading(false)
      }
    }

    loadDashboard()

    return () => {
      cancelled = true
    }
  }, [activePage, dashboardRetry])

  // Load saved conversations, then load the most recently updated conversation.
  useEffect(() => {
    if (activePage !== 'AI Career Assistant' && !isFloatingChatOpen) return
    if (!currentUser) return

    let cancelled = false

    async function loadChatConversations() {
      setChatHistoryLoading(true)
      setChatError('')

      try {
        const conversationsResponse = await getChatConversations()
        if (cancelled) return

        // The API returns { conversations: [...] }, not a bare array.
        const savedConversations = Array.isArray(conversationsResponse)
          ? conversationsResponse
          : Array.isArray(conversationsResponse?.conversations)
            ? conversationsResponse.conversations
            : []
        setChatConversations(savedConversations)

        if (savedConversations.length === 0) {
          setActiveChatConversationId(null)
          setChatMessages([])
          return
        }

        const selectedConversation = savedConversations[0]
        setActiveChatConversationId(selectedConversation.id)
        const history = await getChatHistory(selectedConversation.id)
        if (!cancelled) setChatMessages(history.messages || [])
      } catch (error) {
        if (!cancelled) {
          setChatError(error.message || 'Could not load your saved conversations.')
        }
      } finally {
        if (!cancelled) setChatHistoryLoading(false)
      }
    }

    loadChatConversations()

    return () => {
      cancelled = true
    }
  }, [activePage, isFloatingChatOpen, currentUser])

  async function handleCreateNewChat() {
    if (chatConversationLoading || chatLoading) return

    setChatConversationLoading(true)
    setChatError('')
    try {
      // A new conversation is created by the backend when its first message is sent.
      setActiveChatConversationId(null)
      setChatMessages([])
      setChatInput('')
    } catch (error) {
      setChatError(error.message || 'Could not create a new chat.')
    } finally {
      setChatConversationLoading(false)
    }
  }

  async function handleSelectChatConversation(conversationId) {
    if (!conversationId || conversationId === activeChatConversationId) return

    setActiveChatConversationId(conversationId)
    setChatHistoryLoading(true)
    setChatError('')
    try {
      const history = await getChatHistory(conversationId)
      setChatMessages(history.messages || [])
    } catch (error) {
      setChatError(error.message || 'Could not load this conversation.')
    } finally {
      setChatHistoryLoading(false)
    }
  }

  // Load the user's saved courses when Learning Academy opens.
  useEffect(() => {
    if (activePage !== 'Learning Academy') return

    let cancelled = false

    async function loadCourses() {
      setCoursesLoading(true)
      setCourseError('')
      try {
        const result = await getMyCourses()
        if (!cancelled) setMyCourses(Array.isArray(result) ? result : [])
      } catch (error) {
        if (!cancelled) setCourseError(error.message || 'Could not load your courses.')
      } finally {
        if (!cancelled) setCoursesLoading(false)
      }
    }

    loadCourses()
    return () => { cancelled = true }
  }, [activePage])

  // Load saved courses for the Enrollments and Certificates pages.
  useEffect(() => {
    if (activePage !== 'My Enrollments' && activePage !== 'My Certificates') return

    let cancelled = false

    async function loadProfileCourses() {
      setProfileCoursesLoading(true)
      setProfileCoursesError('')
      try {
        const result = await getMyCourses()
        const courses = Array.isArray(result) ? result : []
        if (cancelled) return
        setProfileCourses(courses)

        if (activePage === 'My Certificates') {
          const details = await Promise.all(
            courses.map(async (course) => {
              try {
                return await getCourse(course.id)
              } catch {
                return null
              }
            })
          )
          if (!cancelled) {
            setCertificateCourses(details.filter((course) => course?.passed === true))
          }
        }
      } catch (error) {
        if (!cancelled) {
          setProfileCoursesError(error.message || 'Could not load your courses.')
        }
      } finally {
        if (!cancelled) setProfileCoursesLoading(false)
      }
    }

    loadProfileCourses()
    return () => { cancelled = true }
  }, [activePage])

  async function handleSaveProfile(event) {
    event.preventDefault()
    if (profileSaving) return

    setProfileSaving(true)
    setProfileError('')
    setProfileSuccess('')
    try {
      const result = await updateProfile({
        full_name: profileForm.full_name.trim(),
        education: profileForm.education,
      })
      setCurrentUser((current) => ({
        ...current,
        ...(result || {}),
        education: result?.education || profileForm.education,
      }))
      setProfileSuccess('Your profile has been updated.')
    } catch (error) {
      setProfileError(error.message || 'Could not save your profile.')
    } finally {
      setProfileSaving(false)
    }
  }

  function openProfilePage(page) {
    const education = currentUser?.education || {}
    setProfileForm({
      full_name: currentUser?.full_name || currentUser?.name || '',
      education: {
        education_level: education.education_level || '',
        qualification: education.qualification || '',
        stream: education.stream || '',
        specialization: education.specialization || '',
        study_year: education.study_year || '',
        career_goal: education.career_goal || '',
      },
    })
    setProfileError('')
    setProfileSuccess('')
    setProfileMenuOpen(false)
    setActivePage(page)
  }

  async function handleGenerateCourse(event) {
    event.preventDefault()
    if (!courseName.trim() || courseGenerating) return

    setCourseGenerating(true)
    setCourseError('')
    setQuizResult(null)
    try {
      const result = await generateCourse(courseName)
      setCourseName('')
      setSelectedCourse(result)
      setAcademyView('course')
      setCourseQuiz(null)
      setQuizAnswers({})
      const refreshed = await getMyCourses()
      setMyCourses(Array.isArray(refreshed) ? refreshed : [])
    } catch (error) {
      setCourseError(error.message || 'Could not generate this course. Please try again.')
    } finally {
      setCourseGenerating(false)
    }
  }

  async function openCourse(courseId) {
    setCourseLoading(true)
    setCourseError('')
    setQuizResult(null)
    setCourseQuiz(null)
    setQuizAnswers({})
    try {
      const result = await getCourse(courseId)
      setSelectedCourse(result)
      setAcademyView('course')
    } catch (error) {
      setCourseError(error.message || 'Could not open this course.')
    } finally {
      setCourseLoading(false)
    }
  }

  async function markLessonComplete(lessonNumber) {
    if (!selectedCourse?.id || lessonSaving) return
    setLessonSaving(true)
    setCourseError('')
    try {
      await completeCourseLesson({
        courseId: selectedCourse.id,
        lessonNumber,
      })
      const refreshed = await getCourse(selectedCourse.id)
      setSelectedCourse(refreshed)
      const courses = await getMyCourses()
      setMyCourses(Array.isArray(courses) ? courses : [])
    } catch (error) {
      setCourseError(error.message || 'Could not save lesson progress.')
    } finally {
      setLessonSaving(false)
    }
  }

  async function startCourseQuiz() {
    if (!selectedCourse?.id) return
    setCourseLoading(true)
    setCourseError('')
    try {
      const result = await getCourseQuiz(selectedCourse.id)
      setCourseQuiz(result.quiz || result)
      setQuizAnswers({})
      setQuizResult(null)
      setAcademyView('quiz')
    } catch (error) {
      setCourseError(error.message || 'Could not load the final quiz.')
    } finally {
      setCourseLoading(false)
    }
  }

  async function handleSubmitCourseQuiz(event) {
    event.preventDefault()
    if (!selectedCourse?.id || quizSubmitting) return
    const questions = courseQuiz?.questions || []
    if (questions.length !== 10 || questions.some((question) =>
      quizAnswers[question.question_number] === undefined
    )) {
      setCourseError('Please answer all 10 questions before submitting.')
      return
    }

    setQuizSubmitting(true)
    setCourseError('')
    try {
      const result = await submitCourseQuiz({
        courseId: selectedCourse.id,
        answers: quizAnswers,
      })
      setQuizResult(result)
      setAcademyView('result')
      const refreshed = await getCourse(selectedCourse.id)
      setSelectedCourse(refreshed)
      const courses = await getMyCourses()
      setMyCourses(Array.isArray(courses) ? courses : [])
    } catch (error) {
      setCourseError(error.message || 'Could not submit your quiz.')
    } finally {
      setQuizSubmitting(false)
    }
  }

  function printCourseCertificate(courseRecord = selectedCourse, resultRecord = quizResult) {
    const course = courseRecord || selectedCourse
    const result = resultRecord || quizResult
    // The quiz result may confirm a pass before the refreshed course record does.
    // Accept either authoritative success flag so the button does not silently do nothing.
    if (!(result?.passed === true || course?.passed === true) || !course?.id) {
      setCourseError('A passed course record is required before printing this certificate. Please refresh the course and try again.')
      return
    }

    const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (char) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    })[char])
    const learner = currentUser?.full_name || currentUser?.name || 'Learner'
    const courseTitle = course.title || 'Completed Course'
    const score = result?.score ?? course.quiz_score
    const total = result?.total ?? course.quiz_total
    const percentage = result?.percentage ?? (
      Number(total) > 0 ? Math.round((Number(score) / Number(total)) * 100) : 0
    )
    const completedDateValue = course.completed_at
    const parsedCompletedDate = completedDateValue ? new Date(completedDateValue) : null
    const completedDate = parsedCompletedDate && !Number.isNaN(parsedCompletedDate.getTime())
      ? parsedCompletedDate.toLocaleDateString(undefined, {
          year: 'numeric', month: 'long', day: 'numeric',
        })
      : 'Date not available'
    const certificateId = course.enrollment_id || course.id
    const certificateWindow = window.open('', '_blank', 'width=1000,height=750')
    if (!certificateWindow) {
      setCourseError('Allow pop-ups to print your certificate.')
      return
    }
    certificateWindow.document.write(`<!doctype html>
      <html><head><title>ReadyForHiring Certificate</title>
      <style>
        *{box-sizing:border-box}body{margin:0;padding:36px;background:#f1f5f9;font-family:Georgia,serif;color:#172554}
        .certificate{max-width:900px;min-height:600px;margin:0 auto;padding:58px;border:12px double #64748b;background:#fff;text-align:center;position:relative}
        .brand{font:700 16px Arial,sans-serif;letter-spacing:5px;color:#2563eb;text-transform:uppercase}
        h1{font-size:44px;margin:38px 0 10px;letter-spacing:2px} .sub{font:14px Arial,sans-serif;letter-spacing:3px;text-transform:uppercase;color:#64748b}
        .name{font-size:36px;margin:26px 0 18px;border-bottom:1px solid #cbd5e1;padding-bottom:14px;display:inline-block;min-width:420px}
        .course{font-size:25px;font-weight:bold;margin:14px 0;color:#1d4ed8}.details{font:14px Arial,sans-serif;color:#475569;line-height:2.1}
        .seal{margin:30px auto 0;width:76px;height:76px;border:3px solid #2563eb;border-radius:50%;display:flex;align-items:center;justify-content:center;font:700 28px Arial;color:#2563eb}
        .footer{display:flex;justify-content:space-between;margin-top:34px;font:12px Arial,sans-serif;color:#64748b}
        @media print{body{padding:0;background:#fff}.certificate{max-width:none;min-height:96vh;border-color:#64748b}}
      </style></head><body><main class="certificate">
      <div class="brand">ReadyForHiring</div><h1>Certificate of Completion</h1>
      <div class="sub">This certificate is proudly presented to</div>
      <div class="name">${escapeHtml(learner)}</div>
      <p class="details">for successfully completing the learning course</p>
      <div class="course">${escapeHtml(courseTitle)}</div>
      <p class="details">Final assessment: ${escapeHtml(score)}/${escapeHtml(total)} (${escapeHtml(percentage)}%)<br>Completion date: ${escapeHtml(completedDate)}<br>Certificate ID: ${escapeHtml(certificateId)}</p>
      <div class="seal">R</div>
      <div class="footer"><span>ReadyForHiring Learning Academy</span><span>Completion certificate · Not an accredited qualification</span></div>
      </main><script>window.onload=()=>window.print()<\/script></body></html>`)
    certificateWindow.document.close()
  }

  async function handleSendChatMessage(event) {
    event.preventDefault()
    const message = chatInput.trim()

    if (!message || chatLoading) return

    setChatLoading(true)
    setChatError('')

    try {
      const result = await sendChatMessage(activeChatConversationId, message)
      const savedConversationId = result.conversation_id || activeChatConversationId
      if (savedConversationId) setActiveChatConversationId(savedConversationId)
      const timestamp = new Date().toISOString()

      // Refresh the saved-chat list so the new conversation title appears.
      const refreshedConversations = await getChatConversations()
      const savedConversations = Array.isArray(refreshedConversations)
        ? refreshedConversations
        : Array.isArray(refreshedConversations?.conversations)
          ? refreshedConversations.conversations
          : []
      setChatConversations(savedConversations)

      setChatMessages((current) => [
        ...current,
        {
          id: `user-${Date.now()}`,
          role: 'user',
          content: result.user_message,
          created_at: timestamp,
        },
        {
          id: `assistant-${Date.now()}`,
          role: 'assistant',
          content: result.assistant_message,
          created_at: timestamp,
        },
      ])
      setChatInput('')
    } catch (error) {
      setChatError(error.message || 'The assistant could not respond. Please try again.')
    } finally {
      setChatLoading(false)
    }
  }


  useEffect(() => {

    if (videoRef.current && cameraStream) {

      videoRef.current.srcObject = cameraStream

    }

  }, [cameraStream, interviewStage])



  useEffect(() => {

    return () => {

      if (cameraStream) {

        cameraStream.getTracks().forEach((track) => track.stop())

      }

    }

  }, [cameraStream])



  // Play the current question through the browser's speech engine.
  // The replay button below also lets the user start playback manually if
  // the browser blocks automatic speech after an asynchronous API request.
  function speakInterviewQuestion() {
    if (!question?.question || !('speechSynthesis' in window)) {
      setVoiceError('Audio playback is not supported in this browser.')
      return
    }

    window.speechSynthesis.cancel()
    window.speechSynthesis.resume()

    const utterance = new SpeechSynthesisUtterance(question.question)
    const availableVoices = window.speechSynthesis.getVoices()
    const englishVoice = availableVoices.find((voice) =>
      /^en(-|_)/i.test(voice.lang)
    )

    if (englishVoice) utterance.voice = englishVoice
    utterance.rate = 0.92
    utterance.pitch = 1
    utterance.volume = 1
    utterance.onstart = () => {
      setIsInterviewerSpeaking(true)
      setVoiceError('')
    }
    utterance.onend = () => setIsInterviewerSpeaking(false)
    utterance.onerror = () => {
      setIsInterviewerSpeaking(false)
      setVoiceError('The interviewer audio did not play. Tap “Repeat question” to try again.')
    }

    window.speechSynthesis.speak(utterance)
  }

  // Automatically speak each new question when AI voice is enabled.
  useEffect(() => {
    if (interviewStage === 'active' && voiceEnabled && question?.question) {
      speakInterviewQuestion()
    }

    return () => {
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel()
      }
      setIsInterviewerSpeaking(false)
    }
  }, [interviewStage, question, voiceEnabled])



  // Clean up microphone and speech when the component is removed.

  useEffect(() => {

    return () => {

      if (recordingTimerRef.current) {

        window.clearInterval(recordingTimerRef.current)

      }



      if (

        mediaRecorderRef.current &&

        mediaRecorderRef.current.state !== 'inactive'

      ) {

        mediaRecorderRef.current.onstop = null

        mediaRecorderRef.current.stop()

      }



      if (microphoneStreamRef.current) {

        microphoneStreamRef.current

          .getTracks()

          .forEach((track) => track.stop())



        microphoneStreamRef.current = null

      }



      if ('speechSynthesis' in window) {

        window.speechSynthesis.cancel()

      }

    }

  }, [])



  async function handleDiscoverCareers(event) {

    event.preventDefault()

    setCareerLoading(true)

    setCareerError('')

    setRecommendations([])



    try {

      // Skills are optional; Career Discovery now asks only for interests.
      const result = await discoverCareers({ interests, skills: '' })

      setRecommendations(result.recommendations || [])

    } catch (error) {

      setCareerError(error.message)

    } finally {

      setCareerLoading(false)

    }

  }



  function stopVoiceRecording() {

    if (recordingTimerRef.current) {

      window.clearInterval(recordingTimerRef.current)

      recordingTimerRef.current = null

    }



    if (

      mediaRecorderRef.current &&

      mediaRecorderRef.current.state !== 'inactive'

    ) {

      mediaRecorderRef.current.stop()

    } else if (microphoneStreamRef.current) {

      microphoneStreamRef.current

        .getTracks()

        .forEach((track) => track.stop())



      microphoneStreamRef.current = null

    }



    setIsRecording(false)

  }





  async function startVoiceRecording() {

    // Lock synchronously before requesting microphone permission. React state
    // alone cannot prevent rapid repeated clicks before the next rerender.
    if (
      isStartingVoiceRecordingRef.current ||
      mediaRecorderRef.current?.state === 'recording' ||
      isTranscribing
    ) {
      return
    }

    isStartingVoiceRecordingRef.current = true
    setIsStartingRecording(true)
    setVoiceError('')
    setInterviewError('')

    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setVoiceError(
        'Voice recording is not supported by this browser. You can type your answer instead.'
      )
      isStartingVoiceRecordingRef.current = false
      setIsStartingRecording(false)
      return
    }

    let stream = null

    try {

      stream = await navigator.mediaDevices.getUserMedia({

        audio: true,

      })



      microphoneStreamRef.current = stream



      const preferredTypes = [

        'audio/webm;codecs=opus',

        'audio/webm',

        'audio/mp4',

      ]



      const mimeType = preferredTypes.find((type) =>

        MediaRecorder.isTypeSupported(type)

      )



      const recorder = mimeType

        ? new MediaRecorder(stream, { mimeType })

        : new MediaRecorder(stream)



      recordingChunksRef.current = []



      recorder.ondataavailable = (event) => {

        if (event.data && event.data.size > 0) {

          recordingChunksRef.current.push(event.data)

        }

      }



      recorder.onerror = () => {

        setVoiceError(

          'Recording failed. Please try again or type your answer.'

        )

      }



      recorder.onstop = async () => {

        const recordingDuration = recordingStartedAtRef.current

          ? Math.max(0, (performance.now() - recordingStartedAtRef.current) / 1000)

          : 0

        recordingStartedAtRef.current = null



        const blobType = recorder.mimeType || 'audio/webm'



        const audioBlob = new Blob(recordingChunksRef.current, {

          type: blobType,

        })



        recordingChunksRef.current = []



        if (microphoneStreamRef.current) {

          microphoneStreamRef.current

            .getTracks()

            .forEach((track) => track.stop())



          microphoneStreamRef.current = null

        }



        if (!audioBlob.size) {

          setVoiceError('No audio was recorded. Please try again.')

          return

        }



        setIsTranscribing(true)

        setVoiceError('')



        try {

          const transcription =
            await transcribeInterviewAudioWithAnalysis(audioBlob)

          setVoiceTranscripts((current) => [...current, transcription.text])

          // Use Whisper's measured audio duration for a consistent pace estimate.
          const measuredDuration = transcription.duration

          setVoiceRecordingDurations((current) => [
            ...current,
            measuredDuration,
          ])

          setVoiceWordTimings((current) => [...current, transcription.words])

          setAnswer((current) =>
            current.trim()
              ? `${current.trim()} ${transcription.text}`
              : transcription.text
          )

        } catch (error) {

          setVoiceError(error.message)

        } finally {

          setIsTranscribing(false)

        }

      }



      mediaRecorderRef.current = recorder

      recordingStartedAtRef.current = performance.now()

      recorder.start()



      setIsRecording(true)

      setRecordingSeconds(0)



      recordingTimerRef.current = window.setInterval(() => {

        setRecordingSeconds((seconds) => seconds + 1)

      }, 1000)

    } catch {

      // Release the microphone if recorder initialization fails after permission.
      if (stream) {
        stream.getTracks().forEach((track) => track.stop())
      }

      if (microphoneStreamRef.current === stream) {
        microphoneStreamRef.current = null
      }

      setVoiceError(

        'Microphone access was denied or is unavailable. Allow microphone permission, or type your answer.'

      )

    } finally {

      isStartingVoiceRecordingRef.current = false
      setIsStartingRecording(false)

    }

  }



  function finishVoiceRecording() {

    if (recordingTimerRef.current) {

      window.clearInterval(recordingTimerRef.current)

      recordingTimerRef.current = null

    }



    if (

      mediaRecorderRef.current &&

      mediaRecorderRef.current.state !== 'inactive'

    ) {

      mediaRecorderRef.current.stop()

    }



    setIsRecording(false)

  }



  function renderVoiceControls(compact = false) {

    return (

      <div className={`${compact ? "mt-2 rounded-lg p-3" : "mt-4 rounded-xl p-4"} border border-slate-700 bg-slate-800/70`}>

        <div className="flex flex-wrap items-center justify-between gap-3">

          <div>

            <p className={`${compact ? "text-xs" : "text-sm"} font-semibold text-white`}>

              Voice answer

            </p>

            <p className={`${compact ? "mt-0.5 text-[11px]" : "mt-1 text-xs"} text-slate-400`}>

              Record your answer, then review the transcript before submitting.

            </p>

          </div>



          <button

            type="button"

            onClick={() =>

              setVoiceEnabled((enabled) => !enabled)

            }

            className={`rounded-lg border border-slate-600 ${compact ? "px-2.5 py-1.5" : "px-3 py-2"} text-xs font-semibold text-slate-200 hover:bg-slate-700`}

          >

            AI voice: {voiceEnabled ? 'On' : 'Off'}

          </button>

        </div>



        <div className={`${compact ? "mt-2" : "mt-3"} flex flex-wrap items-center gap-3`}>

          {!isRecording ? (

            <button

              type="button"

              onClick={startVoiceRecording}

              disabled={isStartingRecording || isTranscribing || interviewLoading}

              className={`rounded-lg bg-red-600 ${compact ? "px-3 py-1.5 text-xs" : "px-4 py-2 text-sm"} font-semibold text-white hover:bg-red-700 disabled:opacity-50`}

            >

              {isStartingRecording

                ? 'Requesting microphone...'

                : isTranscribing

                  ? 'Transcribing...'

                  : '● Record answer'}

            </button>

          ) : (

            <button

              type="button"

              onClick={finishVoiceRecording}

              className={`rounded-lg bg-slate-600 ${compact ? "px-3 py-1.5 text-xs" : "px-4 py-2 text-sm"} font-semibold text-white hover:bg-slate-500`}

            >

              ■ Stop recording

            </button>

          )}



          {isRecording && (

            <span className="text-sm font-semibold text-red-300">

              Recording{' '}

              {Math.floor(recordingSeconds / 60)}:

              {String(recordingSeconds % 60).padStart(2, '0')}

            </span>

          )}

        </div>



        {voiceError && (

          <p className={`${compact ? "mt-2 text-xs" : "mt-3 text-sm"} text-red-400`}>

            {voiceError}

          </p>

        )}

      </div>

    )

  }



  function resetInterview() {

    stopVoiceRecording()



    if ('speechSynthesis' in window) {

      window.speechSynthesis.cancel()

    }



    stopCamera()

    setInterviewStage('setup')

    setInterviewMode('text')

    setInterviewResume(null)

    setInterviewId(null)

    setRoundNumber(1)

    setTotalQuestions(0)

    setCompletedRound(null)

    setNextRound(null)

    setRoundCongratulation('')

    setQuestion(null)

    setQuestionNumber(1)

    setAnswer('')

    setInterviewLoading(false)

    setInterviewError('')

    setFeedback(null)

    setVoiceTranscripts([])

    setVoiceRecordingDurations([])

    setVoiceWordTimings([])

    setVoiceError('')

    setIsTranscribing(false)

    setRecordingSeconds(0)

  }



  async function handleStartInterview(event) {
    event.preventDefault()

    if (!interviewResume) {
      setInterviewError('Please upload your resume PDF.')
      return
    }

    setInterviewLoading(true)
    setInterviewError('')
    setVoiceTranscripts([])
    setVoiceRecordingDurations([])
    setVoiceWordTimings([])
    setCompletedRound(null)
    setNextRound(null)

    try {
      const result = await startInterview(interviewResume)
      setInterviewId(result.interview_id)
      setQuestion(result.question)
      setQuestionNumber(result.question?.question_number || 1)
      setRoundNumber(result.round_number || result.question?.round_number || 1)
      setTotalQuestions(result.total_questions || result.question?.total_questions || 0)
      setInterviewStage('active')
    } catch (error) {
      setInterviewError(error.message)
    } finally {
      setInterviewLoading(false)
    }
  }


  async function startCamera() {

    setCameraError('')



    if (!navigator.mediaDevices?.getUserMedia) {

      setCameraError('Your browser does not support camera access.')

      return false

    }



    try {

      const stream = await navigator.mediaDevices.getUserMedia({

        video: true,

        audio: false,

      })



      setCameraStream(stream)

      setCameraEnabled(true)

      return true

    } catch {

      setCameraError(

        'Camera access was denied or is unavailable. Please allow camera permission in your browser.'

      )

      return false

    }

  }



  function stopCamera() {

    if (cameraStream) {

      cameraStream.getTracks().forEach((track) => track.stop())

      setCameraStream(null)

    }



    setCameraEnabled(false)



    if (videoRef.current) {

      videoRef.current.srcObject = null

    }

  }



  async function toggleCamera() {

    if (cameraEnabled) {

      stopCamera()

      return

    }



    await startCamera()

  }



  async function handleStartCameraInterview(event) {

    event.preventDefault()

    if (!interviewResume) {
      setInterviewError('Please upload your resume PDF.')
      return
    }

    setInterviewMode('camera')



    const cameraStarted = await startCamera()



    if (!cameraStarted) {

      return

    }



    await handleStartInterview(event)

  }



  async function handleSubmitAnswer(event) {
    event.preventDefault()

    // A ref locks immediately, unlike state, which updates on the next render.
    if (isSubmittingInterviewAnswerRef.current) return

    if (isRecording || isTranscribing) {
      setInterviewError('Stop the recording and wait for transcription before submitting.')
      return
    }

    if (!answer.trim()) {
      setInterviewError('Please enter your answer before continuing.')
      return
    }

    isSubmittingInterviewAnswerRef.current = true
    setInterviewLoading(true)
    setInterviewError('')

    try {
      const result = await submitInterviewAnswer({
        interviewId,
        answer: answer.trim(),
      })
      setAnswer('')

      if (result.round_completed && result.waiting_for_confirmation) {
        setCompletedRound(result.completed_round || roundNumber)
        setNextRound(result.next_round || roundNumber + 1)
        setRoundCongratulation(
          result.round_congratulation ||
          `Congratulations! You have completed Round ${result.completed_round || roundNumber}.`
        )
        setInterviewStage('round_complete')
      } else if (result.is_completed) {
        setCompletedRound(3)
        setInterviewStage('feedback')
        await loadInterviewFeedback()
      } else {
        setQuestion(result.next_question)
        setQuestionNumber(result.next_question?.question_number || questionNumber + 1)
        setTotalQuestions(
          result.total_questions || result.next_question?.total_questions || totalQuestions
        )
      }
    } catch (error) {
      setInterviewError(error.message)
    } finally {
      isSubmittingInterviewAnswerRef.current = false
      setInterviewLoading(false)
    }
  }

  async function handleConfirmNextRound() {
    if (!interviewId || !nextRound) return

    setInterviewLoading(true)
    setInterviewError('')

    try {
      const result = await confirmInterviewRound({ interviewId, nextRound })
      setRoundNumber(result.round_number || nextRound)
      setTotalQuestions(result.total_questions || result.question?.total_questions || 0)
      setQuestion(result.question)
      setQuestionNumber(result.question?.question_number || 1)
      setCompletedRound(null)
      setNextRound(null)
      setRoundCongratulation('')
      setAnswer('')
      setInterviewStage('active')
    } catch (error) {
      setInterviewError(error.message)
    } finally {
      setInterviewLoading(false)
    }
  }


  async function loadInterviewFeedback() {

    setInterviewLoading(true)

    setInterviewError('')



    try {

      const result = await getInterviewFeedback(interviewId)

      setFeedback(result)

      setInterviewStage('completed')

    } catch (error) {

      setInterviewError(error.message)

    } finally {

      setInterviewLoading(false)

    }

  }


  async function handleOpenInterviewReport(item) {
    const selectedInterviewId = item?.interview_id

    if (!selectedInterviewId) {
      setDashboardError('This interview report is missing its ID. Please refresh the dashboard and try again.')
      return
    }

    setInterviewLoading(true)
    setDashboardError('')
    setInterviewError('')

    try {
      const result = await getInterviewFeedback(selectedInterviewId)
      setInterviewId(selectedInterviewId)
      setFeedback(result)
      setInterviewStage('completed')
    } catch (error) {
      setDashboardError(error.message || 'Unable to load this interview report. Please try again.')
    } finally {
      setInterviewLoading(false)
    }
  }



  function exitInterview() {

    resetInterview()

    setActivePage('Dashboard')

  }



  const pageClass = isDark

    ? 'bg-slate-950 text-white'

    : 'bg-slate-50 text-slate-900'



  const cardClass = isDark

    ? 'border-slate-700 bg-slate-900'

    : 'border-slate-200 bg-white'



  const mutedTextClass = isDark

    ? 'text-slate-400'

    : 'text-slate-500'

    function renderInterviewSetup() {

    return (

      <div className="mx-auto max-w-3xl">

        <div className={`rounded-2xl border p-8 shadow-sm ${cardClass}`}>

          <div className="mb-6">

            <p className="text-sm font-semibold uppercase tracking-wider text-blue-600">

              AI Interview Practice

            </p>

            <h2 className="mt-2 text-3xl font-bold">

              Prepare for your next interview

            </h2>

            <p className={`mt-3 ${mutedTextClass}`}>

              Upload your resume. The AI will create three rounds of questions based on its contents. You will confirm before starting each new round.

            </p>

          </div>



          <div className="mb-6 grid gap-4 sm:grid-cols-2">

            <button

              type="button"

              onClick={() => setInterviewMode('text')}

              className={`rounded-xl border-2 p-5 text-left transition ${

                interviewMode === 'text'

                  ? 'border-blue-500 bg-blue-500/10 ring-2 ring-blue-500/20'

                  : isDark

                    ? 'border-slate-700'

                    : 'border-slate-200'

              }`}

            >

              <span className="text-2xl">⌨️</span>

              <h3 className="mt-3 font-bold">Text Interview</h3>

              <p className={`mt-1 text-sm ${mutedTextClass}`}>

                Read each question, then type your answer or speak it using the microphone.

              </p>

            </button>



            <button

              type="button"

              onClick={() => setInterviewMode('camera')}

              className={`rounded-xl border-2 p-5 text-left transition ${

                interviewMode === 'camera'

                  ? 'border-blue-500 bg-blue-500/10 ring-2 ring-blue-500/20'

                  : isDark

                    ? 'border-slate-700'

                    : 'border-slate-200'

              }`}

            >

              <span className="text-2xl">📹</span>

              <h3 className="mt-3 font-bold">Camera Interview</h3>

              <p className={`mt-1 text-sm ${mutedTextClass}`}>

                See the AI interviewer on screen and practise speaking with your camera and microphone.

              </p>

            </button>

          </div>



          <form

            onSubmit={

              interviewMode === 'camera'

                ? handleStartCameraInterview

                : handleStartInterview

            }

          >

            <label className="mb-2 block text-sm font-semibold">
              Upload your resume (PDF, maximum 5 MB)
            </label>

            <input
              type="file"
              accept=".pdf,application/pdf"
              onChange={(event) => {
                setInterviewResume(event.target.files?.[0] || null)
                setInterviewError('')
              }}
              className={`w-full rounded-xl border px-4 py-3 outline-none focus:border-blue-500 ${
                isDark
                  ? 'border-slate-700 bg-slate-800 text-white'
                  : 'border-slate-300 bg-white'
              }`}
            />

            {interviewResume && (
              <p className={`mt-2 text-sm ${mutedTextClass}`}>
                Selected: {interviewResume.name}
              </p>
            )}



            {interviewError && (

              <p className="mt-3 text-sm text-red-500">

                {interviewError}

              </p>

            )}



            {cameraError && (

              <p className="mt-3 text-sm text-red-500">

                {cameraError}

              </p>

            )}



            <button

              type="submit"

              disabled={interviewLoading}

              className="mt-6 w-full rounded-xl bg-blue-600 px-5 py-3 font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"

            >

              {interviewLoading

                ? 'Starting...'

                : interviewMode === 'camera'

                  ? 'Start Camera Interview'

                  : 'Start Text Interview'}

            </button>

          </form>

        </div>

      </div>

    )

  }



  function renderRoundComplete() {
    return (
      <div className="min-h-screen bg-slate-50 px-5 py-12 text-slate-900">
        <div className="mx-auto max-w-2xl rounded-3xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-3xl text-emerald-700">✓</div>
          <p className="mt-6 text-sm font-bold uppercase tracking-wider text-emerald-600">
            Round {completedRound} completed
          </p>
          <h1 className="mt-3 text-3xl font-bold">Well done!</h1>
          <p className="mt-4 leading-7 text-slate-600">{roundCongratulation}</p>
          <p className="mt-4 text-sm text-slate-500">
            You have completed this round. Choose whether you want to continue.
          </p>
          {interviewError && <p role="alert" className="mt-4 text-sm text-red-600">{interviewError}</p>}
          <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
            <button
              type="button"
              onClick={handleConfirmNextRound}
              disabled={interviewLoading}
              className="rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              {interviewLoading ? 'Starting next round…' : `Confirm and start Round ${nextRound}`}
            </button>
            <button
              type="button"
              onClick={exitInterview}
              disabled={interviewLoading}
              className="rounded-xl border border-slate-300 px-6 py-3 font-semibold text-slate-700 hover:bg-slate-50"
            >
              Exit interview
            </button>
          </div>
        </div>
      </div>
    )
  }


  function renderCameraWidget() {

    return (

      <div className="absolute right-4 top-20 z-10 w-28 overflow-hidden rounded-xl border-2 border-white/30 bg-slate-800 shadow-2xl sm:right-6 sm:top-20 sm:w-40">

        <div className="relative aspect-[4/3]">

          {cameraEnabled && cameraStream ? (

            <video

              ref={videoRef}

              autoPlay

              muted

              playsInline

              className="h-full w-full scale-x-[-1] object-cover"

            />

          ) : (

            <div className="flex h-full items-center justify-center bg-slate-700">

              <span className="text-2xl">📷</span>

            </div>

          )}



          <span className="absolute bottom-2 left-2 rounded bg-black/60 px-2 py-1 text-[10px] font-semibold text-white">

            You

          </span>

        </div>



        <button

          type="button"

          onClick={toggleCamera}

          className={`w-full py-2 text-[11px] font-semibold text-white ${

            cameraEnabled

              ? 'bg-slate-700 hover:bg-slate-600'

              : 'bg-blue-600 hover:bg-blue-700'

          }`}

        >

          {cameraEnabled ? 'Turn Camera Off' : 'Turn Camera On'}

        </button>

      </div>

    )

  }



  function renderActiveInterview() {

    return (

      <div className="fixed inset-0 z-50 flex h-[100dvh] w-full flex-col overflow-hidden bg-[#9d7e73] text-white">
        {interviewMode === 'camera' && (
          <>
            <img
              src={isInterviewerSpeaking ? interviewerSpeakingAvatar : interviewerIdleAvatar}
              alt="ReadyForHiring male AI interviewer"
              className="pointer-events-none absolute inset-0 z-0 h-full w-full object-contain object-center"
            />
            <div className="pointer-events-none absolute inset-0 z-0 bg-gradient-to-b from-slate-950/45 via-transparent to-slate-950/85" />
          </>
        )}

        <header className="relative z-30 flex shrink-0 items-center justify-between gap-3 border-b border-white/10 bg-slate-950/45 px-4 py-3 backdrop-blur-md sm:px-6">

          <div>

            <h1 className="text-lg font-bold">ReadyForHiring</h1>

            <p className="text-xs text-slate-400">

              Resume-based interview ·{' '}

              {interviewMode === 'camera'

                ? 'Live Interview'

                : 'Text Interview'}

            </p>

          </div>



          <div className="flex items-center gap-4">

            <span className="rounded-full bg-blue-500/20 px-4 py-2 text-xs font-semibold text-blue-200">

              Round {roundNumber} · Question {questionNumber} of {totalQuestions || '…'}

            </span>



            <button

              type="button"

              onClick={exitInterview}

              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white hover:bg-red-700"

            >

              Exit Interview

            </button>

          </div>

        </header>



        {interviewMode === 'camera' ? (
          <main className="relative z-10 flex min-h-0 flex-1 flex-col overflow-hidden">
            <div className="relative min-h-0 flex-1">
              <div className="absolute left-4 top-4 z-10 rounded-full border border-white/20 bg-slate-950/45 px-3 py-1.5 text-[11px] font-medium text-white/90 backdrop-blur-md sm:left-6 sm:top-6">
                <span className={`mr-2 inline-block h-1.5 w-1.5 rounded-full ${isInterviewerSpeaking ? 'animate-pulse bg-emerald-400' : 'bg-slate-300'}`} />
                {isInterviewerSpeaking ? 'Speaking' : 'AI interviewer'}
              </div>
              {renderCameraWidget()}
            </div>

            <section className="relative z-20 shrink-0 border-t border-white/15 bg-slate-950/55 px-4 py-3 shadow-[0_-10px_35px_rgba(2,6,23,0.22)] backdrop-blur-xl sm:px-7 sm:py-3.5">
              <div className="mx-auto max-w-4xl">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0 flex-1">
                    <p className="mb-1 text-[10px] font-semibold uppercase tracking-[.18em] text-blue-200/80">
                      Round {roundNumber} · Question {questionNumber} of {totalQuestions || '…'}
                    </p>
                    <p className="text-sm font-medium leading-6 text-white/95 sm:text-base">
                      {question?.question}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={speakInterviewQuestion}
                    disabled={!voiceEnabled || isInterviewerSpeaking}
                    className="shrink-0 rounded-full border border-white/25 px-3 py-1.5 text-[11px] font-medium text-white/85 transition hover:bg-white/10 disabled:opacity-40"
                    title="Play the current interview question again"
                  >
                    {isInterviewerSpeaking ? 'Speaking…' : 'Repeat question'}
                  </button>
                </div>

                <form onSubmit={handleSubmitAnswer} className="mt-3">
                  <div className="flex items-end gap-2">
                    <textarea
                      value={answer}
                      onChange={(event) => setAnswer(event.target.value)}
                      placeholder="Type your answer here…"
                      rows={1}
                      maxLength={5000}
                      className="min-h-10 max-h-24 min-w-0 flex-1 resize-y rounded-lg border border-white/30 bg-transparent px-3 py-2 text-sm leading-5 text-white outline-none placeholder:text-white/45 focus:border-blue-300 focus:ring-1 focus:ring-blue-300/30"
                    />
                    <button
                      type="submit"
                      disabled={
                        interviewLoading ||
                        isRecording ||
                        isTranscribing ||
                        !answer.trim()
                      }
                      aria-label="Submit answer and go to next question"
                      title="Submit answer"
                      className="shrink-0 rounded-lg border border-blue-300/40 bg-blue-500/90 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      {interviewLoading ? '…' : 'Next →'}
                    </button>
                  </div>
                </form>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                  <div className="flex items-center gap-2">
                    {!isRecording ? (
                      <button
                        type="button"
                        onClick={startVoiceRecording}
                        disabled={isStartingRecording || isTranscribing || interviewLoading}
                        className="rounded-full border border-red-300/40 bg-red-500/15 px-4 py-2 text-sm font-semibold text-red-100 transition hover:bg-red-500/25 disabled:opacity-40"
                      >
                        {isStartingRecording ? 'Requesting microphone…' : isTranscribing ? 'Transcribing…' : '● Record answer'}
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={finishVoiceRecording}
                        className="rounded-full border border-red-300/50 bg-red-500/25 px-4 py-2 text-sm font-semibold text-white"
                      >
                        ■ Stop · {Math.floor(recordingSeconds / 60)}:{String(recordingSeconds % 60).padStart(2, '0')}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setVoiceEnabled((enabled) => !enabled)}
                      className="rounded-full border border-white/20 px-3 py-1 text-[11px] text-white/75 transition hover:bg-white/10"
                    >
                      AI voice {voiceEnabled ? 'On' : 'Off'}
                    </button>
                  </div>
                  <span className="text-[10px] text-white/50">
                    {isTranscribing ? 'Preparing your transcript…' : 'Your answer stays here until you press Next'}
                  </span>
                </div>

                {(voiceError || interviewError || cameraError) && (
                  <p role="alert" className="mt-2 text-xs text-red-200">
                    {voiceError || interviewError || cameraError}
                  </p>
                )}
              </div>
            </section>
          </main>
        ) : (
          <main className="flex min-h-0 flex-1 flex-col overflow-y-auto bg-slate-950 px-5 py-8 text-white sm:px-8 sm:py-10">
            <div className="mx-auto w-full max-w-4xl">
              <div className="mb-10 text-center">
                <div className={`mx-auto mb-6 h-32 w-32 overflow-hidden rounded-full border-4 shadow-lg transition-all duration-500 ${
                  isInterviewerSpeaking
                    ? 'border-blue-400 shadow-blue-500/30'
                    : 'border-blue-500/30 shadow-black/20'
                }`}>
                  <img
                    src={isInterviewerSpeaking ? interviewerSpeakingAvatar : interviewerIdleAvatar}
                    alt="ReadyForHiring male AI interviewer"
                    className="h-full w-full object-cover object-top"
                  />
                </div>
                <h2 className="text-3xl font-bold">AI Interviewer</h2>
                <p className="mt-3 text-lg text-slate-300">Resume-based interview · Round {roundNumber}</p>
              </div>

              <div className="rounded-2xl border border-slate-700 bg-slate-900/70 p-7 shadow-xl sm:p-9">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0 flex-1">
                    <p className="mb-3 text-sm font-semibold uppercase tracking-[.18em] text-blue-300 sm:text-base">
                      Round {roundNumber} · Question {questionNumber} of {totalQuestions || '…'}
                    </p>
                    <p className="text-xl font-medium leading-9 text-white sm:text-2xl sm:leading-10">{question?.question}</p>
                  </div>
                  <button
                    type="button"
                    onClick={speakInterviewQuestion}
                    disabled={!voiceEnabled || isInterviewerSpeaking}
                    className="shrink-0 rounded-full border border-slate-600 px-4 py-2 text-sm text-slate-200 hover:bg-slate-800 disabled:opacity-40"
                  >
                    {isInterviewerSpeaking ? 'Speaking…' : 'Repeat question'}
                  </button>
                </div>

                <form onSubmit={handleSubmitAnswer} className="mt-7">
                  <div className="flex items-end gap-2">
                    <textarea
                      value={answer}
                      onChange={(event) => setAnswer(event.target.value)}
                      placeholder="Type your answer here…"
                      rows={3}
                      maxLength={5000}
                      className="min-h-16 min-w-0 flex-1 resize-y rounded-lg border border-slate-500/70 bg-transparent px-4 py-3 text-lg leading-7 text-white outline-none placeholder:text-slate-400 focus:border-blue-400"
                    />
                    <button
                      type="submit"
                      disabled={interviewLoading || isRecording || isTranscribing || !answer.trim()}
                      className="shrink-0 rounded-lg bg-blue-600 px-6 py-3 text-base font-semibold text-white hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      {interviewLoading ? '…' : 'Next →'}
                    </button>
                  </div>
                </form>

                <div className="mt-4 flex flex-wrap items-center gap-3">
                  {!isRecording ? (
                    <button type="button" onClick={startVoiceRecording} disabled={isStartingRecording || isTranscribing || interviewLoading} className="rounded-full border border-red-400/40 px-3 py-1.5 text-xs font-semibold text-red-300 hover:bg-red-500/10 disabled:opacity-40">
                      {isStartingRecording ? 'Requesting microphone…' : isTranscribing ? 'Transcribing…' : '● Record answer'}
                    </button>
                  ) : (
                    <button type="button" onClick={finishVoiceRecording} className="rounded-full border border-red-400/40 px-3 py-1.5 text-xs font-semibold text-red-200">
                      ■ Stop recording
                    </button>
                  )}
                  <button type="button" onClick={() => setVoiceEnabled((enabled) => !enabled)} className="rounded-full border border-slate-600 px-3 py-1.5 text-xs text-slate-300">
                    AI voice {voiceEnabled ? 'On' : 'Off'}
                  </button>
                  {isRecording && <span className="text-xs text-red-300">{Math.floor(recordingSeconds / 60)}:{String(recordingSeconds % 60).padStart(2, '0')}</span>}
                </div>

                {(voiceError || interviewError) && <p role="alert" className="mt-3 text-xs text-red-400">{voiceError || interviewError}</p>}
              </div>
            </div>
          </main>
        )}
      </div>

    )

  }

    function renderFeedback() {

    const fillerAnalysis = analyzeFillerWords(voiceTranscripts)

    const spokenWordCount = voiceTranscripts.reduce((total, transcript) => {

      const words = transcript.trim().match(/\b[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)?\b/gu)

      return total + (words ? words.length : 0)

    }, 0)

    const totalRecordingSeconds = voiceRecordingDurations.reduce(
      (total, duration) => total + duration,
      0
    )

    // Estimate pauses from gaps between consecutive Whisper word timestamps.
    // Gaps over 1.5 seconds are counted as longer pauses, not as errors.
    const pauseGaps = voiceWordTimings.flatMap((recordingWords) => {
      if (!Array.isArray(recordingWords)) return []

      const orderedWords = [...recordingWords].sort(
        (first, second) => first.start - second.start
      )

      return orderedWords.slice(1).map((word, index) =>
        Math.max(0, word.start - orderedWords[index].end)
      )
    })

    const longPauseGaps = pauseGaps.filter((gap) => gap > 1.5)
    const totalLongPauseSeconds = longPauseGaps.reduce(
      (total, gap) => total + gap,
      0
    )

    const wordsPerMinute = totalRecordingSeconds > 0

      ? Math.round((spokenWordCount / totalRecordingSeconds) * 60)

      : 0

    const speakingPace = wordsPerMinute === 0

      ? 'Not available'

      : wordsPerMinute < 110

        ? 'Slower pace'

        : wordsPerMinute <= 160

          ? 'Conversational pace'

          : 'Faster pace'



    if (interviewLoading) {

      return (

        <div className="flex min-h-screen items-center justify-center bg-slate-50">

          <div className="text-center">

            <div className="mx-auto h-12 w-12 animate-spin rounded-full border-4 border-blue-200 border-t-blue-600" />

            <p className="mt-4 font-semibold text-slate-700">

              Generating your performance report...

            </p>

          </div>

        </div>

      )

    }



    if (interviewError) {

      return (

        <div className="mx-auto max-w-xl p-8 text-center">

          <p className="text-red-600">{interviewError}</p>

          <button

            type="button"

            onClick={loadInterviewFeedback}

            className="mt-5 rounded-xl bg-blue-600 px-5 py-3 font-semibold text-white"

          >

            Try Again

          </button>

        </div>

      )

    }



    if (!feedback) return null



    return (

      <div className="min-h-screen bg-slate-50 text-slate-900">

        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">

          <div className="flex items-center gap-3">

            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-600 font-bold text-white">

              R

            </div>

            <span className="font-bold">ReadyForHiring</span>

          </div>



          <button

            type="button"

            onClick={exitInterview}

            className="text-sm font-semibold text-slate-600 hover:text-blue-600"

          >

            Exit Interview

          </button>

        </header>



        <main className="mx-auto max-w-4xl px-5 py-10">

          <div className="mb-9 text-center">

            <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-green-100 text-3xl text-green-700">

              ✓

            </div>



            <p className="font-bold uppercase tracking-wider text-green-600">

              Interview Completed

            </p>



            <h1 className="mt-3 text-4xl font-bold">

              Your performance report

            </h1>



            <p className="mt-3 text-slate-500">

              Review your results and identify where you can improve.

            </p>

          </div>



          <section className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">

            <div className="bg-gradient-to-r from-blue-700 to-indigo-600 px-8 py-7 text-center text-white">

              <p className="text-sm font-semibold text-blue-100">

                Overall interview score

              </p>



              <p className="mt-2 text-6xl font-bold tracking-tight">

                {feedback.overall_score}

                <span className="text-2xl text-blue-200">/100</span>

              </p>



              <p className="mt-3 text-sm text-blue-100">

                Your performance across all three interview rounds.

              </p>

            </div>

          </section>



          <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">

            <div className="flex flex-wrap items-start justify-between gap-4">

              <div>

                <p className="text-xs font-bold uppercase tracking-wider text-blue-600">

                  Speaking analysis

                </p>

                <h2 className="mt-2 text-xl font-bold text-slate-900">

                  Potential filler words

                </h2>

                <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">

                  Based on your recorded and transcribed answers only. Typed

                  answers are not included.

                </p>

              </div>



              {voiceTranscripts.length > 0 && (

                <div className="min-w-24 rounded-xl bg-blue-50 px-5 py-3 text-center">

                  <p className="text-3xl font-bold text-blue-700">

                    {fillerAnalysis.total}

                  </p>

                  <p className="text-xs font-semibold text-blue-600">

                    detected

                  </p>

                </div>

              )}

            </div>



            {voiceTranscripts.length === 0 ? (

              <p className="mt-5 rounded-xl bg-slate-50 px-4 py-4 text-sm text-slate-600">

                No voice answers were recorded. Speaking analysis will appear

                here when you complete an interview using the microphone.

              </p>

            ) : fillerAnalysis.breakdown.length === 0 ? (

              <p className="mt-5 rounded-xl bg-emerald-50 px-4 py-4 text-sm font-medium text-emerald-800">

                No common filler words were detected in your recorded answers.

              </p>

            ) : (

              <div className="mt-5 flex flex-wrap gap-2">

                {fillerAnalysis.breakdown.map((item) => (

                  <span

                    key={item.label}

                    className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700"

                  >

                    <span className="font-semibold">{item.label}</span>

                    <span className="rounded-full bg-white px-2 py-0.5 text-xs font-bold text-blue-700">

                      {item.count}

                    </span>

                  </span>

                ))}

              </div>

            )}



            <p className="mt-4 text-xs leading-5 text-slate-400">

              This is an automated estimate. Some phrases, such as “basically”

              or “I mean”, can be meaningful depending on context. Use the

              count as a practice signal, not as a judgment of your speaking

              ability.

            </p>

          </section>



          <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">

            <div className="flex flex-wrap items-start justify-between gap-4">

              <div>

                <p className="text-xs font-bold uppercase tracking-wider text-indigo-600">

                  Delivery

                </p>

                <h2 className="mt-2 text-xl font-bold text-slate-900">

                  Speaking pace

                </h2>

                <p className="mt-1 text-sm leading-6 text-slate-500">

                  Estimated from transcribed words and the time spent recording voice answers.

                </p>

              </div>

              {voiceTranscripts.length > 0 && totalRecordingSeconds > 0 && (

                <div className="min-w-28 rounded-xl bg-indigo-50 px-5 py-3 text-center">

                  <p className="text-3xl font-bold text-indigo-700">

                    {wordsPerMinute}

                  </p>

                  <p className="text-xs font-semibold text-indigo-600">words / min</p>

                </div>

              )}

            </div>



            {voiceTranscripts.length === 0 || totalRecordingSeconds <= 0 ? (

              <p className="mt-5 rounded-xl bg-slate-50 px-4 py-4 text-sm text-slate-600">

                Speaking pace is unavailable because no completed voice recordings were measured.

              </p>

            ) : (

              <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">

                <div className="rounded-xl bg-slate-50 p-4">

                  <p className="text-xs font-semibold text-slate-500">Spoken words</p>

                  <p className="mt-1 text-2xl font-bold text-slate-900">{spokenWordCount}</p>

                </div>

                <div className="rounded-xl bg-slate-50 p-4">

                  <p className="text-xs font-semibold text-slate-500">Recording time</p>

                  <p className="mt-1 text-2xl font-bold text-slate-900">{Math.round(totalRecordingSeconds)}s</p>

                </div>

                <div className="rounded-xl bg-slate-50 p-4">

                  <p className="text-xs font-semibold text-slate-500">Estimated pace</p>

                  <p className="mt-1 text-lg font-bold text-indigo-700">{speakingPace}</p>

                </div>

                <div className="rounded-xl bg-slate-50 p-4">

                  <p className="text-xs font-semibold text-slate-500">Long pauses (&gt;1.5s)</p>

                  <p className="mt-1 text-2xl font-bold text-slate-900">{longPauseGaps.length}</p>

                  <p className="mt-1 text-xs text-slate-500">About {totalLongPauseSeconds.toFixed(1)}s between words</p>

                </div>

              </div>

            )}



            <p className="mt-4 text-xs leading-5 text-slate-400">

              Pace uses the full recording duration, including silence. Long pauses are estimated from gaps between recognized word timestamps; background noise, recognition errors, and sentence boundaries can affect this estimate.

            </p>

          </section>



          {Array.isArray(feedback.round_feedback) && feedback.round_feedback.length > 0 && (
            <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">
              <h2 className="text-xl font-bold text-slate-900">Round-wise feedback</h2>
              <div className="mt-5 space-y-5">
                {feedback.round_feedback.map((round) => (
                  <div key={round.round_number} className="rounded-xl border border-slate-200 p-5">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <h3 className="font-bold text-slate-900">Round {round.round_number}</h3>
                      <span className="rounded-full bg-blue-50 px-3 py-1 text-sm font-semibold text-blue-700">
                        {round.score}/100
                      </span>
                    </div>
                    {round.summary && <p className="mt-3 text-sm leading-6 text-slate-600">{round.summary}</p>}
                    <div className="mt-4 grid gap-4 sm:grid-cols-2">
                      <div>
                        <p className="text-sm font-semibold text-emerald-700">Strengths</p>
                        <ul className="mt-2 space-y-1 text-sm text-slate-600">
                          {(round.strengths || []).map((item, index) => <li key={index}>✓ {item}</li>)}
                        </ul>
                      </div>
                      <div>
                        <p className="text-sm font-semibold text-orange-700">Improvements</p>
                        <ul className="mt-2 space-y-1 text-sm text-slate-600">
                          {(round.improvements || []).map((item, index) => <li key={index}>• {item}</li>)}
                        </ul>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          <div className="mt-6 grid gap-6 sm:grid-cols-2">

            <section className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">

              <h2 className="text-lg font-bold text-green-600">

                Your strengths

              </h2>



              <ul className="mt-5 space-y-3 text-sm leading-relaxed text-slate-600">

                {(feedback.strengths || []).map((item, index) => (

                  <li key={index}>✓ {item}</li>

                ))}

              </ul>

            </section>



            <section className="rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">

              <h2 className="text-lg font-bold text-orange-600">

                Areas to improve

              </h2>



              <ul className="mt-5 space-y-3 text-sm leading-relaxed text-slate-600">

                {(feedback.improvements || []).map((item, index) => (

                  <li key={index}>• {item}</li>

                ))}

              </ul>

            </section>

          </div>



          <section className="mt-6 rounded-2xl border border-slate-200 bg-white p-7 shadow-sm">

            <h2 className="text-lg font-bold">Overall feedback</h2>



            <p className="mt-4 whitespace-pre-line text-sm leading-7 text-slate-600">

              {feedback.summary}

            </p>

          </section>



          <div className="mt-8 text-center">

            <button

              type="button"

              onClick={exitInterview}

              className="rounded-xl bg-blue-600 px-7 py-3 font-semibold text-white hover:bg-blue-700"

            >

              Back to Dashboard

            </button>

          </div>

        </main>

      </div>

    )

  }




  function renderLandingPage() {
    const features = [
      {
        number: '01',
        title: 'Discover your direction',
        description: 'Explore career paths that fit your interests, education, and strengths.',
        icon: '◎',
      },
      {
        number: '02',
        title: 'Practice with AI',
        description: 'Build interview confidence with realistic questions and spoken practice.',
        icon: '◉',
      },
      {
        number: '03',
        title: 'Improve your resume',
        description: 'Understand your strengths, skill gaps, and where to improve next.',
        icon: '▤',
      },
    ]

    return (
      <div className="relative min-h-screen overflow-hidden bg-[#080808] text-white">
        <style>{`
          @keyframes rfh-float {
            0%, 100% { transform: translate3d(0, 0, 0); }
            50% { transform: translate3d(0, -18px, 0); }
          }
          @keyframes rfh-glow {
            0%, 100% { opacity: .35; transform: scale(1); }
            50% { opacity: .65; transform: scale(1.08); }
          }
          @keyframes rfh-rise {
            from { opacity: 0; transform: translateY(18px); }
            to { opacity: 1; transform: translateY(0); }
          }
          .rfh-float { animation: rfh-float 9s ease-in-out infinite; }
          .rfh-glow { animation: rfh-glow 8s ease-in-out infinite; }
          .rfh-rise { animation: rfh-rise .8s ease-out both; }
          .rfh-grid {
            background-image: linear-gradient(rgba(148,163,184,.055) 1px, transparent 1px),
              linear-gradient(90deg, rgba(148,163,184,.055) 1px, transparent 1px);
            background-size: 52px 52px;
            mask-image: linear-gradient(to bottom, black, transparent 88%);
          }
        `}</style>

        <div aria-hidden="true" className="pointer-events-none absolute inset-0">
          <div className="rfh-grid absolute inset-0" />
          <div className="rfh-glow absolute -left-40 -top-40 h-[520px] w-[520px] rounded-full bg-[#6C3FC5]/45 blur-[120px]" />
          <div className="rfh-glow absolute right-[-160px] top-24 h-[560px] w-[560px] rounded-full bg-[#16A34A]/25 blur-[130px]" />
          <div className="rfh-float absolute left-[46%] top-[48%] h-40 w-40 rounded-full bg-emerald-400/20 blur-[75px]" />
        </div>

        <header className="relative z-10 mx-auto flex w-full max-w-7xl items-center justify-between px-5 py-6 sm:px-8 lg:px-12">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl border border-white/15 bg-white/10 text-xl font-black shadow-lg shadow-[#6C3FC5]/20 backdrop-blur">
              <span className="bg-gradient-to-br from-[#00E5FF] to-[#B99AFF] bg-clip-text text-transparent">R</span>
            </div>
            <div>
              <p className="text-base font-bold tracking-tight">ReadyForHiring</p>
              <p className="text-[10px] font-semibold uppercase tracking-[.22em] text-slate-500">Career intelligence platform</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => { setAuthMode('login'); setAuthError(''); setShowAuthScreen(true) }}
              className="rounded-xl px-4 py-2.5 text-sm font-semibold text-slate-300 transition hover:bg-white/5 hover:text-white"
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => { setAuthMode('register'); setAuthError(''); setShowAuthScreen(true) }}
              className="rounded-xl border border-[#9B7BFF]/40 bg-[#6C3FC5] px-4 py-2.5 text-sm font-bold text-white shadow-lg shadow-[#6C3FC5]/20 transition hover:-translate-y-0.5 hover:bg-[#8054d8]"
            >
              Get started <span aria-hidden="true">→</span>
            </button>
          </div>
        </header>

        <main className="relative z-10 mx-auto max-w-7xl px-5 pb-20 pt-12 sm:px-8 sm:pt-20 lg:px-12 lg:pb-28">
          <section className="rfh-rise grid items-center gap-14 lg:grid-cols-[1.08fr_.92fr]">
            <div className="max-w-3xl">
              <div className="mb-7 inline-flex items-center gap-2 rounded-full border border-cyan-300/20 bg-cyan-300/[.07] px-4 py-2 text-xs font-semibold tracking-wide text-cyan-200">
                <span className="h-2 w-2 rounded-full bg-cyan-300 shadow-[0_0_12px_rgba(103,232,249,.9)]" />
                YOUR NEXT CHAPTER STARTS HERE
              </div>

              <h1 className="max-w-3xl text-5xl font-black leading-[1.08] tracking-[-.045em] sm:text-6xl lg:text-7xl">
                Turn your potential into
                <span className="block bg-gradient-to-r from-[#A78BFA] via-[#8B5CF6] to-[#4ADE80] bg-clip-text pb-2 text-transparent">
                  career progress.
                </span>
              </h1>

              <p className="mt-7 max-w-xl text-base leading-8 text-slate-400 sm:text-lg">
                Discover where you can go, practise how you get there, and build the skills to move forward — with practical AI-powered career tools in one place.
              </p>

              <div className="mt-9 flex flex-col gap-3 sm:flex-row">
                <button
                  type="button"
                  onClick={() => { setAuthMode('register'); setAuthError(''); setShowAuthScreen(true) }}
                  className="group rounded-xl bg-gradient-to-r from-[#6C3FC5] via-[#8B5CF6] to-[#16A34A] px-7 py-4 text-sm font-bold text-white shadow-xl shadow-[#6C3FC5]/30 transition hover:-translate-y-1 hover:shadow-emerald-500/25"
                >
                  Build your career <span className="ml-2 transition group-hover:translate-x-1">→</span>
                </button>
                <button
                  type="button"
                  onClick={() => { setAuthMode('login'); setAuthError(''); setShowAuthScreen(true) }}
                  className="rounded-xl border border-white/15 bg-white/[.04] px-7 py-4 text-sm font-semibold text-slate-200 backdrop-blur transition hover:border-white/30 hover:bg-white/[.08]"
                >
                  I already have an account
                </button>
              </div>

              <div className="mt-10 flex flex-wrap items-center gap-x-7 gap-y-3 text-xs font-medium text-slate-500">
                <span className="flex items-center gap-2"><span className="text-emerald-300">✓</span> Interview practice</span>
                <span className="flex items-center gap-2"><span className="text-emerald-300">✓</span> Resume insights</span>
                <span className="flex items-center gap-2"><span className="text-emerald-300">✓</span> Career guidance</span>
              </div>
            </div>

            <div className="relative mx-auto w-full max-w-xl rfh-float">
              <div className="absolute inset-8 rounded-[3rem] bg-gradient-to-br from-[#6C3FC5]/45 to-[#16A34A]/25 blur-3xl" />
              <div className="relative overflow-hidden rounded-[2rem] border border-white/15 bg-slate-900/75 p-5 shadow-2xl shadow-black/50 backdrop-blur-xl sm:p-7">
                <div className="flex items-center justify-between border-b border-white/10 pb-5">
                  <div>
                    <p className="text-sm font-bold text-white">Your career workspace</p>
                    <p className="mt-1 text-xs text-slate-500">One place to move forward</p>
                  </div>
                  <span className="rounded-full border border-emerald-300/20 bg-emerald-300/10 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-emerald-300">Ready when you are</span>
                </div>

                <div className="mt-6 rounded-2xl border border-[#9B7BFF]/30 bg-gradient-to-br from-[#6C3FC5]/35 via-[#21183a] to-[#16A34A]/20 p-5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-emerald-200">AI INTERVIEW PRACTICE</span>
                    <span className="text-lg text-emerald-300">◉</span>
                  </div>
                  <p className="mt-4 text-xl font-bold leading-snug">Make your next interview your strongest one.</p>
                  <div className="mt-5 flex items-center gap-2">
                    <span className="h-1.5 flex-1 rounded-full bg-gradient-to-r from-emerald-300 to-violet-400" />
                    <span className="h-1.5 flex-1 rounded-full bg-white/10" />
                    <span className="h-1.5 flex-1 rounded-full bg-white/10" />
                    <span className="h-1.5 flex-1 rounded-full bg-white/10" />
                  </div>
                  <p className="mt-2 text-[11px] text-slate-400">Practice · Get feedback · Improve</p>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-3">
                  <div className="rounded-2xl border border-white/10 bg-white/[.04] p-4">
                    <span className="text-xl text-violet-300">◎</span>
                    <p className="mt-3 text-sm font-bold">Career discovery</p>
                    <p className="mt-1 text-xs leading-5 text-slate-500">Find paths that fit you.</p>
                  </div>
                  <div className="rounded-2xl border border-white/10 bg-white/[.04] p-4">
                    <span className="text-xl text-emerald-300">▤</span>
                    <p className="mt-3 text-sm font-bold">Resume insights</p>
                    <p className="mt-1 text-xs leading-5 text-slate-500">Know what to improve.</p>
                  </div>
                </div>

                <div className="mt-4 flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[.04] p-4">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-400/15 text-lg text-violet-200">✧</div>
                  <div>
                    <p className="text-sm font-bold">AI Career Assistant</p>
                    <p className="mt-1 text-xs text-slate-500">Get guidance for your next step.</p>
                  </div>
                  <span className="ml-auto text-slate-500">↗</span>
                </div>
              </div>
              <div className="absolute -right-3 top-16 hidden rounded-2xl border border-emerald-300/25 bg-slate-900/90 px-4 py-3 shadow-xl backdrop-blur sm:block">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-emerald-300">Your progress</p>
                <p className="mt-1 text-sm font-bold text-white">Learn. Practise. Grow.</p>
              </div>
            </div>
          </section>

          <section className="rfh-rise mt-28" style={{ animationDelay: '180ms' }}>
            <div className="mb-8 max-w-xl">
              <p className="text-xs font-bold uppercase tracking-[.2em] text-emerald-300">A clearer path forward</p>
              <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">Tools for every step of your career journey.</h2>
              <p className="mt-3 leading-7 text-slate-400">Move from figuring out your direction to showing what you can do.</p>
            </div>
            <div className="grid gap-4 md:grid-cols-3">
              {features.map((feature) => (
                <article key={feature.number} className="group rounded-2xl border border-white/10 bg-white/[.035] p-6 transition duration-300 hover:-translate-y-1 hover:border-emerald-400/40 hover:bg-violet-500/[.08]">
                  <div className="flex items-center justify-between">
                    <span className="text-2xl text-cyan-300">{feature.icon}</span>
                    <span className="text-xs font-bold tracking-widest text-slate-600">{feature.number}</span>
                  </div>
                  <h3 className="mt-7 text-lg font-bold">{feature.title}</h3>
                  <p className="mt-3 text-sm leading-7 text-slate-400">{feature.description}</p>
                </article>
              ))}
            </div>
          </section>

          <section className="mt-20 flex flex-col items-start justify-between gap-6 rounded-3xl border border-[#9B7BFF]/30 bg-gradient-to-r from-[#6C3FC5]/25 via-[#21183a]/75 to-[#16A34A]/15 p-7 sm:flex-row sm:items-center sm:p-10">
            <div>
              <p className="text-xs font-bold uppercase tracking-[.2em] text-emerald-300">Take the next step</p>
              <h2 className="mt-3 text-2xl font-bold sm:text-3xl">Your future is built one step at a time.</h2>
              <p className="mt-2 text-sm text-slate-400">Start with a clearer view of what you can do next.</p>
            </div>
            <button
              type="button"
              onClick={() => { setAuthMode('register'); setAuthError(''); setShowAuthScreen(true) }}
              className="shrink-0 rounded-xl bg-gradient-to-r from-[#6C3FC5] to-[#16A34A] px-6 py-3.5 text-sm font-bold text-white shadow-lg shadow-violet-900/30 transition hover:brightness-110"
            >
              Create your account →
            </button>
          </section>
        </main>

        <footer className="relative z-10 border-t border-white/10 px-5 py-7 text-center text-xs text-slate-600">
          © {new Date().getFullYear()} ReadyForHiring. Built to help you move forward.
        </footer>
      </div>
    )
  }

  function renderAuthScreen() {
    const isRegister = authMode === 'register'

    return (
      <div className="relative flex min-h-screen w-full items-center justify-center overflow-x-hidden px-4 py-10 text-slate-100" style={{ background: "radial-gradient(ellipse at top left, rgba(108, 63, 197, 0.24), transparent 42%), radial-gradient(ellipse at bottom right, rgba(0, 229, 255, 0.08), transparent 38%), #080808", minHeight: "100vh", width: "100%" }}>
        <div className="relative z-10 w-full max-w-2xl overflow-hidden rounded-3xl border border-[#6C3FC5]/40 bg-[#12101b] shadow-[0_24px_80px_rgba(0,0,0,0.55)]">
          <div className="bg-gradient-to-br from-[#17132b] via-[#291b46] to-[#43236f] px-7 py-8 text-white sm:px-10">
            <button
              type="button"
              onClick={() => { setShowAuthScreen(false); setAuthError('') }}
              className="mb-5 text-sm font-semibold text-violet-200 transition hover:text-[#00E5FF]"
            >
              ← Back to home
            </button>
            <div className="flex items-center gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-white/15 bg-white/10 text-xl font-bold shadow-inner">R</div>
              <div>
                <p className="text-lg font-bold">ReadyForHiring</p>
                <p className="text-sm text-violet-100">Your career development workspace</p>
              </div>
            </div>
            <h1 className="mt-7 text-2xl font-bold sm:text-3xl">
              {isRegister ? 'Create your account' : 'Welcome back'}
            </h1>
            <p className="mt-2 text-sm text-violet-100">
              {isRegister
                ? 'Tell us about your education so we can personalize your career experience.'
                : 'Sign in to continue your career journey.'}
            </p>
          </div>

          <form onSubmit={handleAuthSubmit} className="space-y-5 bg-[#12101b] px-7 py-8 sm:px-10">
            {isRegister && (
              <div>
                <label htmlFor="auth-full-name" className="mb-2 block text-sm font-semibold text-slate-200">Full name</label>
                <input id="auth-full-name" name="full_name" value={authForm.full_name} onChange={updateAuthField} required minLength={2} maxLength={150} autoComplete="name" className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-4 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="Your full name" />
              </div>
            )}

            <div>
              <label htmlFor="auth-email" className="mb-2 block text-sm font-semibold text-slate-200">Email address</label>
              <input id="auth-email" name="email" type="email" value={authForm.email} onChange={updateAuthField} required autoComplete="email" className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-4 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="you@example.com" />
            </div>

            <div>
              <label htmlFor="auth-password" className="mb-2 block text-sm font-semibold text-slate-200">Password</label>
              <input id="auth-password" name="password" type="password" value={authForm.password} onChange={updateAuthField} required minLength={isRegister ? 8 : 1} maxLength={128} autoComplete={isRegister ? 'new-password' : 'current-password'} className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-4 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder={isRegister ? 'At least 8 characters' : 'Your password'} />
            </div>

            {isRegister && (
              <div className="border-t border-white/10 pt-5">
                <h2 className="text-lg font-bold">Education profile</h2>
                <p className="mt-1 text-sm text-slate-400">Use your current or highest completed education details.</p>

                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="education-level" className="mb-2 block text-sm font-semibold text-slate-200">Education level</label>
                    <select id="education-level" name="education_level" value={authForm.education_level} onChange={updateAuthField} required className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-3 py-3 text-slate-100 outline-none transition focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25">
                      <option>High School</option>
                      <option>Diploma</option>
                      <option>Undergraduate</option>
                      <option>Postgraduate</option>
                      <option>Doctorate</option>
                      <option>Other</option>
                    </select>
                  </div>

                  <div>
                    <label htmlFor="education-qualification" className="mb-2 block text-sm font-semibold text-slate-200">Qualification</label>
                    <input id="education-qualification" name="qualification" value={authForm.qualification} onChange={updateAuthField} required maxLength={150} className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-3 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="e.g. B.Tech, B.Sc Nursing" />
                  </div>

                  <div>
                    <label htmlFor="education-stream" className="mb-2 block text-sm font-semibold text-slate-200">Stream / Branch</label>
                    <input id="education-stream" name="stream" value={authForm.stream} onChange={updateAuthField} required maxLength={150} className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-3 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="e.g. Computer Science, Nursing" />
                  </div>

                  <div>
                    <label htmlFor="education-specialization" className="mb-2 block text-sm font-semibold text-slate-200">Specialization (optional)</label>
                    <input id="education-specialization" name="specialization" value={authForm.specialization} onChange={updateAuthField} maxLength={150} className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-3 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="e.g. AI, Critical Care" />
                  </div>

                  <div>
                    <label htmlFor="education-study-year" className="mb-2 block text-sm font-semibold text-slate-200">Study year / semester</label>
                    <input id="education-study-year" name="study_year" value={authForm.study_year} onChange={updateAuthField} maxLength={80} className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-3 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="e.g. 3rd year, Semester 5" />
                  </div>

                  <div>
                    <label htmlFor="education-career-goal" className="mb-2 block text-sm font-semibold text-slate-200">Career goal (optional)</label>
                    <input id="education-career-goal" name="career_goal" value={authForm.career_goal} onChange={updateAuthField} maxLength={200} className="w-full rounded-xl border border-white/15 bg-[#0b0a12] px-3 py-3 text-slate-100 outline-none transition placeholder:text-slate-500 focus:border-[#8B5CF6] focus:ring-2 focus:ring-[#6C3FC5]/25" placeholder="e.g. Become a data analyst" />
                  </div>
                </div>
              </div>
            )}

            {authError && (
              <p role="alert" className="rounded-xl border border-red-400/30 bg-red-500/10 px-4 py-3 text-sm text-red-300">{authError}</p>
            )}

            <button type="submit" disabled={authSubmitting} className="w-full rounded-xl bg-[#6C3FC5] px-5 py-3.5 font-semibold text-white shadow-lg shadow-[#6C3FC5]/20 transition hover:bg-[#8054d8] hover:shadow-[#6C3FC5]/30 disabled:cursor-not-allowed disabled:opacity-60">
              {authSubmitting ? 'Please wait...' : isRegister ? 'Create account' : 'Sign in'}
            </button>

            <p className="text-center text-sm text-slate-400">
              {isRegister ? 'Already have an account?' : "Don't have an account?"}{' '}
              <button type="button" onClick={() => { setAuthMode(isRegister ? 'login' : 'register'); setAuthError('') }} className="font-semibold text-[#B99AFF] transition hover:text-[#00E5FF] hover:underline">
                {isRegister ? 'Sign in' : 'Create account'}
              </button>
            </p>
          </form>
        </div>
      </div>
    )
  }

  function renderDashboard() {
    const overview = dashboard?.overview
    const scoreHistory = dashboard?.score_history || []
    const latestFeedback = dashboard?.latest_feedback
    const careerRecommendations =
      dashboard?.latest_career_discovery?.recommendations || []

    const stats = [
      {
        label: 'Interview sessions',
        value: overview?.total_interviews ?? '—',
        detail: 'Practice sessions started',
        icon: '◉',
        tone: 'blue',
      },
      {
        label: 'Completed interviews',
        value: overview?.completed_interviews ?? '—',
        detail: 'Reports ready to review',
        icon: '✓',
        tone: 'violet',
      },
      {
        label: 'Average score',
        value: overview?.average_score == null
          ? '—'
          : `${Math.round(overview.average_score)}/100`,
        detail: 'Across completed interviews',
        icon: '↗',
        tone: 'cyan',
      },
    ]

    return (
      <div className="rfh-dashboard">
        <section className="rfh-dashboard-hero">
          <div className="rfh-dashboard-hero-copy">
            <span className="rfh-eyebrow"><span className="rfh-live-dot" /> YOUR CAREER WORKSPACE</span>
            <h1>Make your next move <span>your best one.</span></h1>
            <p>Build confidence, understand your strengths, and take the next step in your career with practical AI-powered tools.</p>
            <div className="rfh-hero-actions">
              <button type="button" className="rfh-primary-action" onClick={() => setActivePage('AI Interview')}>
                Start an interview <span aria-hidden="true">→</span>
              </button>
              <button type="button" className="rfh-secondary-action" onClick={() => setActivePage('Career Discovery')}>
                Explore careers
              </button>
            </div>
          </div>
          <div className="rfh-hero-visual" aria-hidden="true">
            <div className="rfh-orbit rfh-orbit-one" />
            <div className="rfh-orbit rfh-orbit-two" />
            <div className="rfh-hero-core"><span>R</span></div>
            <div className="rfh-float-card rfh-float-top"><span className="rfh-float-icon">✦</span><span><strong>Keep growing</strong><small>One step at a time</small></span></div>
            <div className="rfh-float-card rfh-float-bottom"><span className="rfh-float-check">✓</span><span><strong>Your next chapter</strong><small>Starts with practice</small></span></div>
          </div>
        </section>

        {dashboardLoading && (
          <div className="rfh-notice">Loading your latest career progress…</div>
        )}
        {dashboardError && (
          <div className="rfh-error-notice">
            <span>{dashboardError}</span>
            <button type="button" onClick={() => setDashboardRetry((count) => count + 1)}>Try again</button>
          </div>
        )}

        <section className="rfh-section-block">
          <div className="rfh-section-heading">
            <div><span className="rfh-section-kicker">AT A GLANCE</span><h2>Your progress</h2></div>
            <span className="rfh-section-note">Your activity, all in one place</span>
          </div>
          <div className="rfh-stats-grid">
            {stats.map((stat) => (
              <article key={stat.label} className={`rfh-stat-card rfh-stat-${stat.tone}`}>
                <div className="rfh-stat-top"><span>{stat.label}</span><span className="rfh-stat-icon">{stat.icon}</span></div>
                <strong className="rfh-stat-value">{stat.value}</strong>
                <span className="rfh-stat-detail">{stat.detail}</span>
              </article>
            ))}
          </div>
        </section>

        <section className="rfh-section-block">
          <div className="rfh-section-heading">
            <div><span className="rfh-section-kicker">YOUR PERFORMANCE</span><h2>Recent interview activity</h2></div>
            <button type="button" className="rfh-text-action" onClick={() => setActivePage('AI Interview')}>Practice again <span>→</span></button>
          </div>
          <div className="rfh-insights-grid">
            <article className="rfh-panel rfh-score-panel">
              <div className="rfh-panel-heading"><div><span className="rfh-panel-icon">▥</span><h3>Interview scores</h3></div><span className="rfh-panel-caption">LATEST {Math.min(scoreHistory.length, 6)}</span></div>
              {dashboardLoading && !dashboard ? (
                <p className="rfh-empty-state">Loading interview history…</p>
              ) : dashboardError && !dashboard ? (
                <p className="rfh-empty-state">Interview history is unavailable. Please retry.</p>
              ) : scoreHistory.length === 0 ? (
                <div className="rfh-empty-state"><span className="rfh-empty-icon">◎</span><strong>Your progress starts here</strong><p>Complete an AI interview and your scores will appear here.</p><button type="button" onClick={() => setActivePage('AI Interview')}>Start practicing →</button></div>
              ) : (
                <div className="rfh-score-list">
                  {scoreHistory.slice(0, 6).map((item) => {
                    const score = Math.max(0, Math.min(100, Number(item.overall_score) || 0))
                    return (
                      <button
                        type="button"
                        className="rfh-score-row w-full cursor-pointer border-0 bg-transparent p-0 text-left transition-opacity hover:opacity-80 disabled:cursor-wait disabled:opacity-60"
                        key={item.interview_id}
                        onClick={() => handleOpenInterviewReport(item)}
                        disabled={interviewLoading}
                        aria-label={`View ${item.role || 'interview'} report, score ${item.overall_score ?? 'unavailable'} out of 100`}
                      >
                        <div className="rfh-score-meta"><strong>{item.role || 'Interview'}</strong><span>{item.created_at ? new Date(item.created_at).toLocaleDateString() : 'Date unavailable'}</span></div>
                        <div className="rfh-score-track"><span style={{ width: `${score}%` }} /></div>
                        <strong className="rfh-score-number">{item.overall_score ?? '—'}<small>/100</small></strong>
                      </button>
                    )
                  })}
                </div>
              )}
            </article>

            <article className="rfh-panel rfh-feedback-panel">
              <div className="rfh-panel-heading"><div><span className="rfh-panel-icon">✧</span><h3>Latest feedback</h3></div><span className="rfh-panel-caption">AI INSIGHTS</span></div>
              {dashboardLoading && !dashboard ? (
                <p className="rfh-empty-state">Loading your feedback…</p>
              ) : dashboardError && !dashboard ? (
                <p className="rfh-empty-state">Latest feedback is unavailable. Please retry.</p>
              ) : !latestFeedback ? (
                <div className="rfh-empty-state"><span className="rfh-empty-icon">✦</span><strong>Feedback that moves you forward</strong><p>After your next completed interview, your strengths and improvement tips will show here.</p></div>
              ) : (
                <>
                  <div className="rfh-feedback-summary"><div><strong>{latestFeedback.role || 'Latest interview'}</strong><span>Most recent completed session</span></div><b>{latestFeedback.overall_score ?? '—'}<small>/100</small></b></div>
                  {latestFeedback.summary && <p className="rfh-feedback-description">{latestFeedback.summary}</p>}
                  <div className="rfh-feedback-columns">
                    <div className="rfh-feedback-good"><span>WHAT WENT WELL</span><ul>{(latestFeedback.strengths || []).slice(0, 3).map((item, index) => <li key={index}>{item}</li>)}</ul></div>
                    <div className="rfh-feedback-grow"><span>ROOM TO GROW</span><ul>{(latestFeedback.improvements || []).slice(0, 3).map((item, index) => <li key={index}>{item}</li>)}</ul></div>
                  </div>
                </>
              )}
            </article>
          </div>
        </section>

        {careerRecommendations.length > 0 && (
          <section className="rfh-section-block">
            <div className="rfh-section-heading"><div><span className="rfh-section-kicker">PERSONALISED FOR YOU</span><h2>Career paths to explore</h2></div><button type="button" className="rfh-text-action" onClick={() => setActivePage('Career Discovery')}>View discovery <span>→</span></button></div>
            <div className="rfh-recommendation-grid">
              {careerRecommendations.slice(0, 3).map((career, index) => (
                <article className="rfh-recommendation-card" key={`${career.title || career.name || 'career'}-${index}`}>
                  <span className="rfh-recommendation-number">0{index + 1}</span>
                  <strong>{formatCareerTitle(career)}</strong>
                  {career.match_score != null && <span className="rfh-match-score">{career.match_score}% match</span>}
                </article>
              ))}
            </div>
          </section>
        )}

        <section className="rfh-section-block rfh-tools-section">
          <div className="rfh-section-heading"><div><span className="rfh-section-kicker">TOOLS FOR YOUR NEXT STEP</span><h2>Your career toolkit</h2></div></div>
          <div className="rfh-tool-grid">
            {[
              { title: 'Career discovery', description: 'Find paths that align with your interests, skills and goals.', icon: '◎', page: 'Career Discovery', tone: 'blue' },
              { title: 'AI interview practice', description: 'Build confidence with realistic questions and useful feedback.', icon: '◉', page: 'AI Interview', tone: 'violet' },
              { title: 'Resume insights', description: 'Spot gaps and make your resume stronger for your target role.', icon: '▤', page: 'Resume Analysis', tone: 'cyan' },
              { title: 'Career assistant', description: 'Get practical guidance when you are deciding what comes next.', icon: '✧', page: 'AI Career Assistant', tone: 'amber' },
            ].map((tool) => (
              <button type="button" key={tool.page} className={`rfh-tool-card rfh-tool-${tool.tone}`} onClick={() => setActivePage(tool.page)}>
                <span className="rfh-tool-icon">{tool.icon}</span><strong>{tool.title}</strong><p>{tool.description}</p><span className="rfh-tool-link">Explore tool <span>↗</span></span>
              </button>
            ))}
          </div>
        </section>
      </div>
    )
  }

  function renderCareerDiscovery() {
    return (
      <div className="mx-auto max-w-4xl">
        <div className="mb-7">
          <h1 className="text-3xl font-bold">Career Discovery</h1>
          <p className={`mt-2 ${mutedTextClass}`}>
            Find career paths based on the interests you share.
          </p>
        </div>

        <form
          onSubmit={handleDiscoverCareers}
          className={`rounded-2xl border p-7 shadow-sm ${cardClass}`}
        >
          <label className="mb-2 block text-sm font-semibold">
            What are your interests?
          </label>

          <textarea
            value={interests}
            onChange={(event) => setInterests(event.target.value)}
            rows={3}
            placeholder="e.g. Technology, design, problem solving..."
            className={`w-full rounded-xl border px-4 py-3 outline-none focus:border-blue-500 ${
              isDark
                ? 'border-slate-700 bg-slate-800'
                : 'border-slate-300 bg-white'
            }`}
          />

          {careerError && (
            <p className="mt-3 text-sm text-red-500">{careerError}</p>
          )}

          <button
            type="submit"
            disabled={careerLoading}
            className="mt-6 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {careerLoading ? 'Discovering...' : 'Discover Careers'}
          </button>
        </form>

        {recommendations.length > 0 && (
          <div className="mt-8">
            <h2 className="mb-5 text-xl font-bold">Your recommendations</h2>

            <div className="grid gap-4 md:grid-cols-2">
              {recommendations.map((career, index) => (
                <article
                  key={`${career.career_id || career.title || 'career'}-${index}`}
                  className={`rounded-2xl border p-6 shadow-sm ${cardClass}`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <h3 className="text-lg font-bold">
                      {formatCareerTitle(career)}
                    </h3>

                    {career.match_score != null && (
                      <span className="shrink-0 rounded-lg bg-blue-50 px-3 py-1.5 text-sm font-bold text-blue-700">
                        {career.match_score}% match
                      </span>
                    )}
                  </div>

                  {career.stream_relevance && (
                    <span
                      className={`mt-3 inline-flex rounded-full px-3 py-1 text-xs font-semibold ${
                        career.stream_relevance === 'Related to your stream'
                          ? isDark
                            ? 'bg-green-950 text-green-300'
                            : 'bg-green-50 text-green-700'
                          : isDark
                            ? 'bg-violet-950 text-violet-300'
                            : 'bg-violet-50 text-violet-700'
                      }`}
                    >
                      {career.stream_relevance}
                    </span>
                  )}

                  {(career.reason || career.description) && (
                    <p className={`mt-3 text-sm leading-6 ${mutedTextClass}`}>
                      {career.reason || career.description}
                    </p>
                  )}

                  {Array.isArray(career.matching_skills) &&
                    career.matching_skills.length > 0 && (
                      <div className="mt-4">
                        <h4 className="text-xs font-bold uppercase tracking-wide text-green-600">
                          Matching skills
                        </h4>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {career.matching_skills.map((skill, skillIndex) => (
                            <span
                              key={`${skill}-${skillIndex}`}
                              className={`rounded-full px-3 py-1 text-xs font-medium ${
                                isDark
                                  ? 'bg-green-950 text-green-300'
                                  : 'bg-green-50 text-green-700'
                              }`}
                            >
                              {skill}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                  {Array.isArray(career.skill_gaps) &&
                    career.skill_gaps.length > 0 && (
                      <div className="mt-4">
                        <h4 className="text-xs font-bold uppercase tracking-wide text-orange-600">
                          Skills to develop
                        </h4>
                        <div className="mt-2 flex flex-wrap gap-2">
                          {career.skill_gaps.map((skill, skillIndex) => (
                            <span
                              key={`${skill}-${skillIndex}`}
                              className={`rounded-full px-3 py-1 text-xs font-medium ${
                                isDark
                                  ? 'bg-orange-950 text-orange-300'
                                  : 'bg-orange-50 text-orange-700'
                              }`}
                            >
                              {skill}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                  {Array.isArray(career.next_steps) &&
                    career.next_steps.length > 0 && (
                      <div className="mt-4">
                        <h4 className="text-xs font-bold uppercase tracking-wide text-blue-600">
                          Recommended next steps
                        </h4>
                        <ul className={`mt-2 space-y-2 text-sm ${mutedTextClass}`}>
                          {career.next_steps.map((step, stepIndex) => (
                            <li key={`${step}-${stepIndex}`} className="flex gap-2">
                              <span className="font-bold text-blue-600">•</span>
                              <span>{step}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                  <button
                    type="button"
                    onClick={() => {
                      setSelectedCareerRoadmap(career)
                      setActivePage('Career Roadmap')
                    }}
                    className="mt-6 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-bold text-white transition hover:bg-blue-700"
                  >
                    Explore career roadmap <span aria-hidden="true">→</span>
                  </button>
                </article>
              ))}
            </div>
          </div>
        )}
      </div>
    )
  }


  function renderCareerRoadmap() {
    return (
      <div className="mx-auto max-w-7xl">
        <CareerRoadmap
          career={null}
          isDark={isDark}
        />
      </div>
    )
  }

  async function handleResumeAnalysis(event) {
    event.preventDefault()
    setResumeError('')
    setResumeAnalysis(null)

    if (!resumeFile) {
      setResumeError('Please select a PDF resume.')
      return
    }

    if (!resumeTargetRole.trim()) {
      setResumeError('Please enter the job role you are targeting.')
      return
    }

    setResumeLoading(true)
    try {
      const result = await analyzeResume({
        resume: resumeFile,
        targetRole: resumeTargetRole.trim(),
      })
      setResumeAnalysis(result)
    } catch (error) {
      setResumeError(error.message || 'Resume analysis failed. Please try again.')
    } finally {
      setResumeLoading(false)
    }
  }

  function renderResumeAnalysis() {
    const report = resumeAnalysis

    function renderList(title, items, colorClass = mutedTextClass) {
      if (!Array.isArray(items) || items.length === 0) return null

      return (
        <section className={`rounded-2xl border p-6 shadow-sm ${cardClass}`}>
          <h3 className="font-bold">{title}</h3>
          <ul className={`mt-3 space-y-2 text-sm leading-6 ${colorClass}`}>
            {items.map((item, index) => (
              <li key={`${title}-${index}`} className="flex gap-2">
                <span aria-hidden="true">•</span>
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </section>
      )
    }

    return (
      <div className="mx-auto max-w-5xl">
        <div className="mb-7">
          <h1 className="text-3xl font-bold">Resume Analysis</h1>
          <p className={`mt-2 ${mutedTextClass}`}>
            Upload your PDF resume to identify strengths, skill gaps, and improvements for your target role.
          </p>
        </div>

        <form onSubmit={handleResumeAnalysis} className={`rounded-2xl border p-6 shadow-sm sm:p-8 ${cardClass}`}>
          <div>
            <label htmlFor="resume-target-role" className="mb-2 block text-sm font-semibold">
              Target job role
            </label>
            <input
              id="resume-target-role"
              type="text"
              value={resumeTargetRole}
              onChange={(event) => setResumeTargetRole(event.target.value)}
              maxLength={150}
              required
              placeholder="e.g. Software Developer, Registered Nurse, Civil Engineer"
              className={`w-full rounded-xl border px-4 py-3 outline-none focus:border-blue-500 ${
                isDark ? 'border-slate-700 bg-slate-800 text-white' : 'border-slate-300 bg-white'
              }`}
            />
          </div>

          <div className="mt-5">
            <label htmlFor="resume-pdf" className="mb-2 block text-sm font-semibold">
              Resume PDF
            </label>
            <input
              id="resume-pdf"
              type="file"
              accept=".pdf,application/pdf"
              onChange={(event) => {
                setResumeFile(event.target.files?.[0] || null)
                setResumeAnalysis(null)
                setResumeError('')
              }}
              required
              className={`block w-full rounded-xl border p-3 text-sm ${
                isDark ? 'border-slate-700 bg-slate-800 text-slate-200' : 'border-slate-300 bg-white text-slate-700'
              }`}
            />
            <p className={`mt-2 text-xs ${mutedTextClass}`}>
              PDF only, maximum 5 MB. Scanned image-only PDFs are not supported.
            </p>
            {resumeFile && (
              <p className={`mt-2 text-sm ${mutedTextClass}`}>
                Selected: {resumeFile.name} ({(resumeFile.size / (1024 * 1024)).toFixed(2)} MB)
              </p>
            )}
          </div>

          {resumeError && (
            <p role="alert" className="mt-4 rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-700">
              {resumeError}
            </p>
          )}

          <button
            type="submit"
            disabled={resumeLoading}
            className="mt-6 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {resumeLoading ? 'Analyzing resume...' : 'Analyze Resume'}
          </button>
        </form>

        {resumeLoading && (
          <div className={`mt-6 rounded-xl border p-5 text-sm ${cardClass}`}>
            Your resume is being analyzed. This may take a few moments.
          </div>
        )}

        {report && (
          <div className="mt-8 space-y-6">
            <section className={`rounded-2xl border p-6 shadow-sm sm:p-8 ${cardClass}`}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Resume report</p>
                  <h2 className="mt-2 text-2xl font-bold">{report.target_role}</h2>
                  <p className={`mt-3 max-w-3xl text-sm leading-6 ${mutedTextClass}`}>{report.summary}</p>
                </div>
                <div className="min-w-28 rounded-2xl bg-blue-50 px-5 py-4 text-center text-blue-800">
                  <p className="text-3xl font-bold tabular-nums">{report.overall_score}<span className="text-base">/100</span></p>
                  <p className="mt-1 text-xs font-semibold">AI assessment</p>
                </div>
              </div>
              <p className={`mt-4 text-xs ${mutedTextClass}`}>
                This is an AI-generated assessment, not a guaranteed ATS score or hiring prediction.
              </p>
            </section>

            <div className="grid gap-5 md:grid-cols-2">
              {renderList('Strengths', report.strengths, 'text-green-600')}
              {renderList('Areas to improve', report.improvements, 'text-orange-600')}
              {renderList('Skills found in your resume', report.skills_found)}
              {renderList('Skills to develop', report.missing_skills, 'text-orange-600')}
            </div>

            {renderList('ATS feedback', report.ats_feedback)}
            {renderList('Recommended actions', report.recommended_actions, 'text-blue-600')}

            <button
              type="button"
              onClick={() => {
                setResumeAnalysis(null)
                setResumeError('')
              }}
              className={`rounded-xl border px-5 py-3 text-sm font-semibold ${
                isDark ? 'border-slate-700 hover:bg-slate-800' : 'border-slate-300 hover:bg-slate-100'
              }`}
            >
              Analyze another resume
            </button>
          </div>
        )}
      </div>
    )
  }

  function renderChatAssistant() {
    return (
      <div className="mx-auto flex max-w-4xl flex-col">
        <div className="mb-6">
          <h1 className="text-3xl font-bold">AI Career Assistant</h1>
          <p className={`mt-2 ${mutedTextClass}`}>
            Ask questions about careers, education, skills, interviews, and your next professional steps.
          </p>
        </div>

        <section className={`flex min-h-[560px] flex-col overflow-hidden rounded-2xl border shadow-sm ${cardClass}`}>
          <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-4 dark:border-slate-700">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 text-xl text-blue-700">
              ✧
            </div>
            <div className="min-w-0 flex-1">
              <h2 className="font-bold">ReadyForHiring Assistant</h2>
              <p className={`text-xs ${mutedTextClass}`}>
                Your saved conversations stay available when you return
              </p>
            </div>
            <select
              aria-label="Select saved conversation"
              value={activeChatConversationId || ''}
              onChange={(event) => handleSelectChatConversation(event.target.value)}
              disabled={chatHistoryLoading || chatConversationLoading || chatConversations.length === 0}
              className={`max-w-40 rounded-lg border px-2 py-2 text-xs ${isDark ? 'border-slate-700 bg-slate-800 text-white' : 'border-slate-300 bg-white text-slate-800'}`}
            >
              {chatConversations.length === 0 ? (
                <option value="">No saved chats</option>
              ) : (
                chatConversations.map((conversation) => (
                  <option key={conversation.id} value={conversation.id}>
                    {conversation.title || 'New chat'}
                  </option>
                ))
              )}
            </select>
            <button
              type="button"
              onClick={handleCreateNewChat}
              disabled={chatConversationLoading || chatLoading}
              className="shrink-0 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"
            >
              {chatConversationLoading ? 'Creating…' : 'New chat'}
            </button>
          </div>

          <div
            className={`flex-1 space-y-4 overflow-y-auto p-5 ${
              isDark ? 'bg-slate-950/40' : 'bg-slate-50/70'
            }`}
            aria-live="polite"
            aria-label="Conversation messages"
          >
            {chatHistoryLoading ? (
              <p className={`py-12 text-center text-sm ${mutedTextClass}`}>
                Loading your conversation...
              </p>
            ) : chatMessages.length === 0 ? (
              <div className="mx-auto max-w-lg py-14 text-center">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-100 text-2xl text-blue-700">
                  ✧
                </div>
                <h3 className="mt-4 text-lg font-bold">What would you like help with?</h3>
                <p className={`mt-2 text-sm leading-6 ${mutedTextClass}`}>
                  Start with a specific question. The assistant can use your saved education profile to make its guidance more relevant.
                </p>
                <div className="mt-5 flex flex-wrap justify-center gap-2">
                  {[
                    'What skills should I develop for my career goal?',
                    'How can I improve my resume?',
                    'Help me prepare for an interview.',
                  ].map((suggestion) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => setChatInput(suggestion)}
                      className={`rounded-full border px-3 py-2 text-xs font-medium transition ${
                        isDark
                          ? 'border-slate-700 hover:bg-slate-800'
                          : 'border-slate-300 bg-white hover:bg-slate-100'
                      }`}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              chatMessages.map((message) => (
                <div
                  key={message.id}
                  className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 shadow-sm ${
                      message.role === 'user'
                        ? 'rounded-br-md bg-blue-600 text-white'
                        : isDark
                          ? 'rounded-bl-md border border-slate-700 bg-slate-800 text-slate-100'
                          : 'rounded-bl-md border border-slate-200 bg-white text-slate-800'
                    }`}
                  >
                    <p className="mb-1 text-[11px] font-bold uppercase tracking-wide opacity-70">
                      {message.role === 'user' ? 'You' : 'Career Assistant'}
                    </p>
                    <div className="break-words text-sm leading-7">
                      {renderAssistantMarkdown(message.content, isDark)}
                    </div>
                  </div>
                </div>
              ))
            )}

            {chatLoading && (
              <div className="flex justify-start">
                <div className={`rounded-2xl rounded-bl-md border px-4 py-3 text-sm ${
                  isDark ? 'border-slate-700 bg-slate-800' : 'border-slate-200 bg-white'
                }`}>
                  <span className={mutedTextClass}>Career Assistant is thinking...</span>
                </div>
              </div>
            )}
          </div>

          {chatError && (
            <p role="alert" className="border-t border-red-200 bg-red-50 px-5 py-3 text-sm text-red-700">
              {chatError}
            </p>
          )}

          <form onSubmit={handleSendChatMessage} className="border-t border-slate-200 p-4 dark:border-slate-700">
            <label htmlFor="career-chat-input" className="sr-only">
              Your message
            </label>
            <div className="flex items-end gap-3">
              <textarea
                id="career-chat-input"
                value={chatInput}
                onChange={(event) => setChatInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter' && !event.shiftKey) {
                    event.preventDefault()
                    event.currentTarget.form.requestSubmit()
                  }
                }}
                maxLength={4000}
                rows={2}
                placeholder="Ask your career question..."
                disabled={chatLoading || chatHistoryLoading}
                className={`max-h-36 min-h-12 flex-1 resize-y rounded-xl border px-4 py-3 text-sm outline-none focus:border-blue-500 disabled:opacity-60 ${
                  isDark
                    ? 'border-slate-700 bg-slate-800 text-white placeholder:text-slate-400'
                    : 'border-slate-300 bg-white text-slate-900'
                }`}
              />
              <button
                type="submit"
                disabled={!chatInput.trim() || chatLoading || chatHistoryLoading}
                className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {chatLoading ? 'Sending...' : 'Send'}
              </button>
            </div>
            <p className={`mt-2 text-right text-xs ${mutedTextClass}`}>
              Enter to send · Shift + Enter for a new line · {chatInput.length}/4000
            </p>
          </form>
        </section>
      </div>
    )
  }

  function renderLearningAcademy() {
    const modules = selectedCourse?.course_content?.modules || []
    const allLessons = modules.flatMap((module, moduleIndex) =>
      (module.lessons || []).map((lesson, lessonIndex) => ({
        ...lesson,
        moduleTitle: module.title || `Module ${moduleIndex + 1}`,
        moduleIndex,
        lessonIndex,
      }))
    )
    const completedLessons = selectedCourse?.completed_lessons || []
    const progress = allLessons.length
      ? Math.round((completedLessons.length / allLessons.length) * 100)
      : 0
    const courseContent = selectedCourse?.course_content || {}

    const panelClass = `rounded-2xl border p-5 sm:p-7 ${cardClass}`
    const fieldClass = `w-full rounded-xl border px-4 py-3 outline-none focus:border-blue-500 ${
      isDark ? 'border-slate-700 bg-slate-800 text-white' : 'border-slate-300 bg-white text-slate-900'
    }`

    return (
      <div className="mx-auto max-w-6xl space-y-7">
        <section className="overflow-hidden rounded-3xl border border-blue-400/20 bg-gradient-to-br from-blue-950 via-slate-900 to-violet-950 p-7 text-white sm:p-9">
          <p className="text-xs font-bold uppercase tracking-[.2em] text-cyan-300">ReadyForHiring · Learning Academy</p>
          <h1 className="mt-3 text-3xl font-black tracking-tight sm:text-4xl">Learn a skill. Prove what you know.</h1>
          <p className="mt-3 max-w-2xl text-sm leading-7 text-slate-300">Create a course on a topic you want to learn. Work through the lessons, complete the final assessment, and earn a ReadyForHiring certificate when you pass.</p>
          <div className="mt-5 flex flex-wrap gap-2 text-xs font-semibold text-slate-200">
            <span className="rounded-full border border-white/15 bg-white/10 px-3 py-2">AI-generated lessons</span>
            <span className="rounded-full border border-white/15 bg-white/10 px-3 py-2">Progress tracking</span>
            <span className="rounded-full border border-white/15 bg-white/10 px-3 py-2">Final quiz · 70% to pass</span>
          </div>
        </section>

        {courseError && <div role="alert" className="rounded-xl border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-700">{courseError}</div>}

        {academyView === 'library' && (
          <>
            <section className={panelClass}>
              <div className="mb-4">
                <h2 className="text-xl font-bold">Create a new course</h2>
                <p className={`mt-1 text-sm ${mutedTextClass}`}>Enter a subject or skill. AI will build a structured course with modules and lessons.</p>
              </div>
              <form onSubmit={handleGenerateCourse} className="flex flex-col gap-3 sm:flex-row">
                <input value={courseName} onChange={(event) => setCourseName(event.target.value)} maxLength={150} required placeholder="e.g. Python for beginners, Digital Marketing, Excel" className={fieldClass} />
                <button type="submit" disabled={courseGenerating || !courseName.trim()} className="shrink-0 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50">{courseGenerating ? 'Generating course…' : 'Generate course →'}</button>
              </form>
              {courseGenerating && <p className={`mt-3 text-sm ${mutedTextClass}`}>The AI is preparing your course. This can take a little time.</p>}
            </section>

            <section>
              <div className="mb-4 flex items-end justify-between gap-3">
                <div><p className="text-xs font-bold uppercase tracking-wider text-blue-500">Your library</p><h2 className="mt-1 text-2xl font-bold">My courses</h2></div>
                <span className={`text-sm ${mutedTextClass}`}>{myCourses.length} saved</span>
              </div>
              {coursesLoading ? <div className={panelClass}>Loading your courses…</div> : myCourses.length === 0 ? (
                <div className={`${panelClass} text-center`}>
                  <div className="text-4xl">▣</div><h3 className="mt-3 text-lg font-bold">Your learning starts here</h3>
                  <p className={`mt-2 text-sm ${mutedTextClass}`}>Generate your first course above. It will be saved to your account.</p>
                </div>
              ) : (
                <div className="grid gap-4 md:grid-cols-2">
                  {myCourses.map((course) => {
                    const courseProgress = course.lesson_count ? Math.round((course.completed_lesson_count / course.lesson_count) * 100) : 0
                    return (
                      <article key={course.id} className={`${panelClass} flex flex-col`}>
                        <div className="flex items-start justify-between gap-3">
                          <span className="rounded-full bg-blue-500/10 px-3 py-1 text-xs font-bold uppercase text-blue-500">{course.difficulty || 'Self-paced'}</span>
                          <span className={`text-xs ${mutedTextClass}`}>{course.estimated_hours || '—'} hours</span>
                        </div>
                        <h3 className="mt-4 text-xl font-bold">{course.title}</h3>
                        <p className={`mt-2 flex-1 text-sm leading-6 ${mutedTextClass}`}>{course.description}</p>
                        <div className="mt-5 flex justify-between text-xs"><span>{course.completed_lesson_count || 0} / {course.lesson_count || 0} lessons</span><strong>{courseProgress}%</strong></div>
                        <div className={`mt-2 h-2 overflow-hidden rounded-full ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}><div className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400" style={{ width: `${courseProgress}%` }} /></div>
                        <div className="mt-5 flex items-center justify-between gap-3">
                          <span className={`text-xs font-semibold ${course.status === 'completed' ? 'text-emerald-500' : mutedTextClass}`}>{course.status === 'completed' ? 'Lessons complete' : course.status === 'not_started' ? 'Not started' : 'In progress'}</span>
                          <button type="button" onClick={() => openCourse(course.id)} className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700">Open course →</button>
                        </div>
                      </article>
                    )
                  })}
                </div>
              )}
            </section>
          </>
        )}

        {academyView === 'course' && selectedCourse && (
          <section className="space-y-5">
            <button type="button" onClick={() => setAcademyView('library')} className={`text-sm font-semibold ${mutedTextClass} hover:text-blue-500`}>← Back to my courses</button>
            <div className={panelClass}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="max-w-3xl"><p className="text-xs font-bold uppercase tracking-wider text-blue-500">{courseContent.difficulty || selectedCourse.difficulty || 'Learning path'}</p><h2 className="mt-2 text-2xl font-bold sm:text-3xl">{selectedCourse.title}</h2><p className={`mt-3 text-sm leading-7 ${mutedTextClass}`}>{courseContent.description || selectedCourse.description}</p></div>
                <div className="rounded-xl bg-blue-500/10 px-4 py-3 text-center"><strong className="text-2xl text-blue-500">{progress}%</strong><p className={`text-xs ${mutedTextClass}`}>complete</p></div>
              </div>
              <div className={`mt-5 h-2.5 overflow-hidden rounded-full ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}><div className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400" style={{ width: `${progress}%` }} /></div>
              {courseContent.learning_outcomes?.length > 0 && <div className="mt-5"><h3 className="font-bold">What you’ll learn</h3><ul className={`mt-2 grid gap-2 text-sm sm:grid-cols-2 ${mutedTextClass}`}>{courseContent.learning_outcomes.map((outcome, index) => <li key={index}>✓ {outcome}</li>)}</ul></div>}
            </div>

            {modules.map((module, moduleIndex) => (
              <article key={`${module.title}-${moduleIndex}`} className={panelClass}>
                <div className="mb-4"><p className="text-xs font-bold uppercase tracking-wider text-blue-500">Module {moduleIndex + 1}</p><h3 className="mt-1 text-xl font-bold">{module.title}</h3>{module.description && <p className={`mt-2 text-sm ${mutedTextClass}`}>{module.description}</p>}</div>
                <div className="space-y-4">
                  {(module.lessons || []).map((lesson, lessonIndex) => {
                    const lessonNumber = allLessons.findIndex((item) => item.moduleIndex === moduleIndex && item.lessonIndex === lessonIndex) + 1
                    const done = completedLessons.includes(lessonNumber)
                    return (
                      <div key={`${lesson.title}-${lessonIndex}`} className={`rounded-xl border p-4 ${isDark ? 'border-slate-700 bg-slate-800/60' : 'border-slate-200 bg-slate-50'}`}>
                        <div className="flex flex-wrap items-start justify-between gap-3"><div><p className={`text-xs font-semibold ${mutedTextClass}`}>LESSON {lessonNumber}</p><h4 className="mt-1 font-bold">{lesson.title}</h4></div><span className={`rounded-full px-3 py-1 text-xs font-bold ${done ? 'bg-emerald-500/10 text-emerald-500' : 'bg-slate-500/10 text-slate-500'}`}>{done ? 'Completed ✓' : 'Not completed'}</span></div>
                        <div className={`mt-3 text-sm leading-7 ${mutedTextClass}`}>{renderAssistantMarkdown(lesson.content, isDark)}</div>
                        {lesson.key_points?.length > 0 && <div className="mt-4"><h5 className="text-sm font-bold">Key points</h5><ul className={`mt-2 list-disc space-y-1 pl-5 text-sm ${mutedTextClass}`}>{lesson.key_points.map((point, index) => <li key={index}>{point}</li>)}</ul></div>}
                        {lesson.example && <div className={`mt-4 rounded-lg p-4 text-sm ${isDark ? 'bg-slate-900' : 'bg-blue-50'}`}><p className="mb-1 font-bold">Example</p><p className={mutedTextClass}>{lesson.example}</p></div>}
                        {lesson.practice_task && <div className="mt-4"><p className="text-sm font-bold">Try it yourself</p><p className={`mt-1 text-sm ${mutedTextClass}`}>{lesson.practice_task}</p></div>}
                        {!done && <button type="button" onClick={() => markLessonComplete(lessonNumber)} disabled={lessonSaving} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{lessonSaving ? 'Saving…' : 'Mark lesson complete'}</button>}
                      </div>
                    )
                  })}
                </div>
              </article>
            ))}

            <div className={`${panelClass} flex flex-wrap items-center justify-between gap-4`}>
              <div><h3 className="font-bold">Final assessment</h3><p className={`mt-1 text-sm ${mutedTextClass}`}>Complete every lesson to unlock the 10-question quiz. You need 70% to pass.</p></div>
              <button type="button" disabled={completedLessons.length < allLessons.length || !allLessons.length || courseLoading || selectedCourse.passed} onClick={startCourseQuiz} className="rounded-xl bg-violet-600 px-5 py-3 text-sm font-bold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50">{courseLoading ? 'Loading quiz…' : selectedCourse.passed ? 'Assessment passed ✓' : 'Start final quiz →'}</button>
            </div>
          </section>
        )}

        {academyView === 'quiz' && courseQuiz && (
          <section className="space-y-5">
            <button type="button" onClick={() => setAcademyView('course')} className={`text-sm font-semibold ${mutedTextClass} hover:text-blue-500`}>← Back to lessons</button>
            <div className={panelClass}>
              <p className="text-xs font-bold uppercase tracking-wider text-violet-500">Final assessment</p><h2 className="mt-2 text-2xl font-bold">{courseQuiz.title || `${selectedCourse?.title} · Final Quiz`}</h2><p className={`mt-2 text-sm ${mutedTextClass}`}>{courseQuiz.instructions || 'Choose one answer for each question. You need 70% to pass.'}</p>
            </div>
            <form onSubmit={handleSubmitCourseQuiz} className="space-y-4">
              {(courseQuiz.questions || []).map((question) => (
                <fieldset key={question.question_number} className={panelClass}>
                  <legend className="px-1 text-base font-bold">{question.question_number}. {question.question}</legend>
                  <div className="mt-3 space-y-2">
                    {(question.options || []).map((option, optionIndex) => (
                      <label key={optionIndex} className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 text-sm ${quizAnswers[question.question_number] === optionIndex ? 'border-blue-500 bg-blue-500/10' : isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                        <input type="radio" name={`question-${question.question_number}`} value={optionIndex} checked={quizAnswers[question.question_number] === optionIndex} onChange={() => setQuizAnswers((current) => ({ ...current, [question.question_number]: optionIndex }))} className="mt-0.5 accent-blue-600" />
                        <span>{option}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ))}
              <button type="submit" disabled={quizSubmitting || (courseQuiz.questions || []).length !== 10} className="rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white hover:bg-blue-700 disabled:opacity-50">{quizSubmitting ? 'Submitting answers…' : 'Submit final quiz'}</button>
            </form>
          </section>
        )}

        {academyView === 'result' && quizResult && (
          <section className={`${panelClass} mx-auto max-w-3xl text-center`}>
            <div className={`mx-auto flex h-16 w-16 items-center justify-center rounded-full text-3xl ${quizResult.passed ? 'bg-emerald-500/10 text-emerald-500' : 'bg-orange-500/10 text-orange-500'}`}>{quizResult.passed ? '✓' : '!'}</div>
            <p className={`mt-4 text-xs font-bold uppercase tracking-wider ${quizResult.passed ? 'text-emerald-500' : 'text-orange-500'}`}>{quizResult.passed ? 'Assessment passed' : 'Keep learning'}</p>
            <h2 className="mt-2 text-3xl font-black">{quizResult.percentage}%</h2>
            <p className={`mt-2 ${mutedTextClass}`}>{quizResult.message}</p>
            <p className="mt-3 text-sm font-semibold">Your score: {quizResult.score} / {quizResult.total}</p>
            {quizResult.passed ? (
              <div className="mt-7 rounded-2xl border border-emerald-500/30 bg-emerald-500/5 p-5">
                <h3 className="text-xl font-bold">You earned your certificate.</h3>
                <p className={`mt-2 text-sm ${mutedTextClass}`}>This is a ReadyForHiring course-completion certificate, not an accredited qualification.</p>
                <button type="button" onClick={printCourseCertificate} className="mt-4 rounded-xl bg-emerald-600 px-5 py-3 font-semibold text-white hover:bg-emerald-700">Print certificate ↗</button>
              </div>
            ) : (
              <div className="mt-7 rounded-xl border border-orange-500/20 p-5 text-left"><p className="text-sm font-semibold">The final quiz can only be submitted once for this course. Your current result is saved. Generate a new course if you want another assessment attempt.</p></div>
            )}
            <button type="button" onClick={() => setAcademyView('library')} className={`mt-6 rounded-xl border px-5 py-3 text-sm font-semibold ${isDark ? 'border-slate-700 hover:bg-slate-800' : 'border-slate-300 hover:bg-slate-100'}`}>Back to my courses</button>
          </section>
        )}

        {courseLoading && academyView === 'library' && <p className={`text-sm ${mutedTextClass}`}>Loading course…</p>}
      </div>
    )
  }

  function renderPlaceholder(title, description) {

    return (

      <section className={`rounded-2xl border p-8 shadow-sm ${cardClass}`}>

        <h1 className="text-3xl font-bold">{title}</h1>



        <p className={`mt-4 ${mutedTextClass}`}>

          {description}

        </p>



        <button

          type="button"

          onClick={() => setActivePage('Dashboard')}

          className="mt-6 rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700"

        >

          Back to Dashboard

        </button>

      </section>

    )

  }



  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-blue-200 border-t-blue-600" />
          <p className="mt-4 text-sm font-medium text-slate-600">Checking your account...</p>
        </div>
      </div>
    )
  }

  if (!currentUser) {
    return showAuthScreen ? renderAuthScreen() : renderLandingPage()
  }

  if (interviewStage === 'active') {
    return renderActiveInterview()
  }

  if (interviewStage === 'round_complete') {
    return renderRoundComplete()
  }



  if (

    interviewStage === 'feedback' ||

    interviewStage === 'completed'

  ) {

    return renderFeedback()

  }



  return (

    <div data-theme={isDark ? "dark" : "light"} className={`rfh-app-shell flex min-h-screen ${pageClass}`}>

      {sidebarOpen && (

        <button

          type="button"

          aria-label="Close navigation"

          onClick={() => setSidebarOpen(false)}

          className="fixed inset-0 z-20 bg-black/40 lg:hidden"

        />

      )}



      <aside

        className={`fixed inset-y-0 left-0 z-30 flex w-64 flex-col border-r transition-transform lg:static lg:translate-x-0 ${

          isDark

            ? 'border-slate-800 bg-slate-900'

            : 'border-slate-200 bg-white'

        } ${sidebarCollapsed ? 'lg:hidden' : ''} ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}`}

      >

        <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-6">

          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-600 text-xl font-bold text-white">

            R

          </div>



          <div>

            <h1 className="text-lg font-bold">ReadyForHiring</h1>



            <p className={`text-xs ${mutedTextClass}`}>

              Your career companion

            </p>

          </div>

        </div>



        <div className="flex-1 px-4 py-6">

          <p className={`mb-4 px-2 text-xs font-bold uppercase tracking-wider ${mutedTextClass}`}>

            Workspace

          </p>



          <nav className="space-y-2">

            {navigation.map((item) => (

              <button

                type="button"

                key={item.name}

                onClick={() => {

                  setActivePage(item.name)

                  setSidebarOpen(false)

                  setSidebarCollapsed(true)

                }}

                className={`flex w-full items-center gap-3 rounded-xl px-4 py-4 text-left text-sm font-semibold transition ${

                  activePage === item.name

                    ? 'bg-blue-600 text-white'

                    : isDark

                      ? 'text-slate-300 hover:bg-slate-800'

                      : 'text-slate-600 hover:bg-slate-100'

                }`}

              >

                <span className="text-lg">{item.icon}</span>

                {item.name}

              </button>

            ))}

          </nav>

        </div>



        <div className="border-t border-slate-200 px-4 py-5">

          <button

            type="button"

            onClick={() => {

              setActivePage('Settings')

              setSidebarOpen(false)

              setSidebarCollapsed(true)

            }}

            className={`flex w-full items-center gap-3 rounded-xl px-4 py-3 text-sm font-semibold ${

              activePage === 'Settings'

                ? 'bg-blue-600 text-white'

                : isDark

                  ? 'text-slate-300 hover:bg-slate-800'

                  : 'text-slate-600 hover:bg-slate-100'

            }`}

          >

            <span className="text-lg">⚙️</span>

            Settings

          </button>



          <p className={`mt-5 border-t border-slate-200 pt-5 text-sm font-bold ${mutedTextClass}`}>

            ReadyForHiring

          </p>

        </div>

      </aside>



      <div className="flex min-w-0 flex-1 flex-col">

        <header

          className={`flex items-center justify-between border-b px-5 py-5 ${

            isDark

              ? 'border-slate-800 bg-slate-900'

              : 'border-slate-200 bg-white'

          }`}

        >

          <div className="flex items-center gap-4">

            <button

              type="button"

              onClick={() => {

                setSidebarCollapsed((collapsed) => !collapsed)

                setSidebarOpen((open) => !open)

              }}

              className="text-2xl"

              aria-label="Toggle navigation"

            >

              ☰

            </button>



            <div>

              <h2 className="font-bold">

                {activePage === 'Settings'

                  ? 'Settings'

                  : activePage}

              </h2>



              <p className={`text-xs ${mutedTextClass}`}>

                Your personal career workspace

              </p>

            </div>

          </div>



          <div className="flex items-center gap-3">

            <span className={`hidden text-sm sm:block ${mutedTextClass}`}>
              {`Welcome, ${currentUser.full_name || currentUser.name || 'there'}`}
            </span>

            <div className="relative">
              <button
                type="button"
                onClick={() => setProfileMenuOpen((open) => !open)}
                aria-expanded={profileMenuOpen}
                aria-label="Open profile menu"
                className={`flex h-10 w-10 items-center justify-center rounded-full bg-blue-100 font-bold text-blue-700 ring-2 ring-transparent transition hover:ring-blue-400`}
              >
                {(currentUser.full_name || currentUser.name || currentUser.email || 'U')
                  .trim()
                  .charAt(0)
                  .toUpperCase()}
              </button>

              {profileMenuOpen && (
                <div className={`absolute right-0 z-50 mt-3 w-60 overflow-hidden rounded-xl border shadow-xl ${isDark ? 'border-slate-700 bg-slate-900' : 'border-slate-200 bg-white'}`}>
                  <div className={`border-b px-4 py-3 ${isDark ? 'border-slate-700' : 'border-slate-100'}`}>
                    <p className="truncate text-sm font-semibold">{currentUser.full_name || currentUser.name || 'Student'}</p>
                    <p className={`truncate text-xs ${mutedTextClass}`}>{currentUser.email}</p>
                  </div>
                  {[
                    ['Profile', 'Edit your personal and academic details'],
                    ['My Enrollments', 'View your saved courses'],
                    ['My Certificates', 'View passed course certificates'],
                    ['Account Settings', 'Manage appearance and account'],
                  ].map(([page, description]) => (
                    <button
                      key={page}
                      type="button"
                      onClick={() => openProfilePage(page)}
                      className={`block w-full px-4 py-3 text-left transition ${isDark ? 'hover:bg-slate-800' : 'hover:bg-slate-50'}`}
                    >
                      <span className="block text-sm font-semibold">{page}</span>
                      <span className={`mt-0.5 block text-xs ${mutedTextClass}`}>{description}</span>
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => { setProfileMenuOpen(false); handleLogout() }}
                    className={`w-full border-t px-4 py-3 text-left text-sm font-semibold text-red-500 ${isDark ? 'border-slate-700 hover:bg-slate-800' : 'border-slate-100 hover:bg-slate-50'}`}
                  >
                    Log out
                  </button>
                </div>
              )}
            </div>

          </div>

        </header>



        <main className="flex-1 p-5 sm:p-8">

          {activePage === 'Dashboard' && renderDashboard()}



          {activePage === 'Career Discovery' &&

            renderCareerDiscovery()}

          {activePage === 'Career Roadmap' && renderCareerRoadmap()}

          {activePage === 'AI Interview' &&

            renderInterviewSetup()}



          {activePage === 'Resume Analysis' && renderResumeAnalysis()}



          {activePage === 'AI Career Assistant' && renderChatAssistant()}

          {activePage === 'Learning Academy' && renderLearningAcademy()}

          {activePage === 'Profile' && (
            <section className={`mx-auto max-w-4xl rounded-2xl border p-6 sm:p-8 ${cardClass}`}>
              <div className="mb-7">
                <p className="text-xs font-bold uppercase tracking-wider text-blue-500">Student account</p>
                <h1 className="mt-2 text-2xl font-bold">My Profile</h1>
                <p className={`mt-2 text-sm ${mutedTextClass}`}>Update your personal details and academic background. You can change your stream at any time.</p>
              </div>
              <form onSubmit={handleSaveProfile} className="space-y-6">
                <div>
                  <h2 className="mb-4 text-sm font-bold uppercase tracking-wide">Personal information</h2>
                  <label className={`mb-2 block text-sm font-medium ${mutedTextClass}`}>Full name</label>
                  <input
                    value={profileForm.full_name}
                    onChange={(event) => setProfileForm((current) => ({ ...current, full_name: event.target.value }))}
                    required
                    minLength={2}
                    maxLength={150}
                    className={`w-full rounded-xl border px-4 py-3 outline-none focus:border-blue-500 ${isDark ? 'border-slate-700 bg-slate-950 text-white' : 'border-slate-200 bg-white text-slate-900'}`}
                  />
                  <p className={`mt-2 text-xs ${mutedTextClass}`}>Email: {currentUser.email} (email changes are not supported here).</p>
                </div>

                <div>
                  <h2 className="mb-4 text-sm font-bold uppercase tracking-wide">Academic information</h2>
                  <div className="grid gap-4 sm:grid-cols-2">
                    {[
                      ['education_level', 'Education level', 'e.g. Undergraduate'],
                      ['qualification', 'Qualification', 'e.g. B.Tech'],
                      ['stream', 'Stream', 'e.g. Computer Science, Commerce, Arts'],
                      ['specialization', 'Specialization', 'Optional'],
                      ['study_year', 'Study year', 'e.g. 2nd year'],
                      ['career_goal', 'Career goal', 'e.g. Software Developer'],
                    ].map(([field, label, placeholder]) => (
                      <label key={field} className="block">
                        <span className={`mb-2 block text-sm font-medium ${mutedTextClass}`}>{label}</span>
                        <input
                          value={profileForm.education[field]}
                          onChange={(event) => setProfileForm((current) => ({
                            ...current,
                            education: { ...current.education, [field]: event.target.value },
                          }))}
                          maxLength={field === 'career_goal' ? 200 : 150}
                          placeholder={placeholder}
                          className={`w-full rounded-xl border px-4 py-3 outline-none focus:border-blue-500 ${isDark ? 'border-slate-700 bg-slate-950 text-white placeholder:text-slate-600' : 'border-slate-200 bg-white text-slate-900 placeholder:text-slate-400'}`}
                        />
                      </label>
                    ))}
                  </div>
                </div>
                {profileError && <p role="alert" className="text-sm text-red-500">{profileError}</p>}
                {profileSuccess && <p role="status" className="text-sm text-emerald-500">{profileSuccess}</p>}
                <button type="submit" disabled={profileSaving} className="rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60">
                  {profileSaving ? 'Saving...' : 'Save profile'}
                </button>
              </form>
            </section>
          )}

          {activePage === 'My Enrollments' && (
            <section className={`mx-auto max-w-5xl rounded-2xl border p-6 sm:p-8 ${cardClass}`}>
              <h1 className="text-2xl font-bold">My Enrollments</h1>
              <p className={`mt-2 text-sm ${mutedTextClass}`}>Courses you have generated and saved in Learning Academy.</p>
              {profileCoursesLoading ? (
                <p className={`mt-8 text-sm ${mutedTextClass}`}>Loading your courses...</p>
              ) : profileCoursesError ? (
                <p role="alert" className="mt-8 text-sm text-red-500">{profileCoursesError}</p>
              ) : profileCourses.length === 0 ? (
                <div className={`mt-8 rounded-xl border border-dashed p-8 text-center ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                  <p className="font-semibold">No courses yet</p>
                  <p className={`mt-2 text-sm ${mutedTextClass}`}>Generate your first course in Learning Academy.</p>
                  <button type="button" onClick={() => setActivePage('Learning Academy')} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white">Open Learning Academy</button>
                </div>
              ) : (
                <div className="mt-6 grid gap-4 md:grid-cols-2">
                  {profileCourses.map((course) => (
                    <article key={course.id} className={`rounded-xl border p-5 ${isDark ? 'border-slate-700 bg-slate-950/50' : 'border-slate-200 bg-slate-50'}`}>
                      <div className="flex items-start justify-between gap-3">
                        <h2 className="font-bold">{course.title}</h2>
                        <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${course.status === 'completed' ? 'bg-emerald-500/10 text-emerald-500' : 'bg-blue-500/10 text-blue-500'}`}>{course.status || 'In progress'}</span>
                      </div>
                      <p className={`mt-2 line-clamp-3 text-sm ${mutedTextClass}`}>{course.description}</p>
                      <p className={`mt-3 text-xs ${mutedTextClass}`}>{course.completed_lesson_count || 0} / {course.lesson_count || 0} lessons completed</p>
                      <button type="button" onClick={async () => {
                        setActivePage('Learning Academy')
                        setCourseLoading(true)
                        try {
                          const detail = await getCourse(course.id)
                          setSelectedCourse(detail)
                          setAcademyView('course')
                        } catch (error) {
                          setCourseError(error.message || 'Could not open this course.')
                        } finally {
                          setCourseLoading(false)
                        }
                      }} className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white">Continue course</button>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {activePage === 'My Certificates' && (
            <section className={`mx-auto max-w-5xl rounded-2xl border p-6 sm:p-8 ${cardClass}`}>
              <h1 className="text-2xl font-bold">My Certificates</h1>
              <p className={`mt-2 text-sm ${mutedTextClass}`}>Certificates are available only after passing a course's final quiz.</p>
              {profileCoursesLoading ? (
                <p className={`mt-8 text-sm ${mutedTextClass}`}>Checking completed courses...</p>
              ) : profileCoursesError ? (
                <p role="alert" className="mt-8 text-sm text-red-500">{profileCoursesError}</p>
              ) : certificateCourses.length === 0 ? (
                <div className={`mt-8 rounded-xl border border-dashed p-8 text-center ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                  <p className="font-semibold">No certificates earned yet</p>
                  <p className={`mt-2 text-sm ${mutedTextClass}`}>Complete a course and pass its final quiz to earn a ReadyForHiring certificate.</p>
                </div>
              ) : (
                <div className="mt-6 grid gap-4 md:grid-cols-2">
                  {certificateCourses.map((course) => (
                    <article key={course.id || course.course_id} className={`rounded-xl border p-5 ${isDark ? 'border-slate-700 bg-slate-950/50' : 'border-slate-200 bg-slate-50'}`}>
                      <div className="text-2xl">🏅</div>
                      <h2 className="mt-3 font-bold">{course.title}</h2>
                      <p className={`mt-2 text-sm ${mutedTextClass}`}>Final quiz passed · {course.quiz_score}/{course.quiz_total}</p>
                      <div className="mt-4 flex flex-wrap gap-2">
                        <button type="button" onClick={() => printCourseCertificate(course, null)} className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700">View / Download Certificate ↗</button>
                        <button type="button" onClick={() => {
                          setActivePage('Learning Academy')
                          setSelectedCourse(course)
                          setAcademyView('course')
                        }} className={`rounded-lg border px-4 py-2 text-sm font-semibold ${isDark ? 'border-slate-600 text-slate-200 hover:bg-slate-800' : 'border-slate-300 text-slate-700 hover:bg-slate-100'}`}>View course</button>
                      </div>
                    </article>
                  ))}
                </div>
              )}
              <p className={`mt-6 text-xs ${mutedTextClass}`}>ReadyForHiring completion certificates are not accredited academic qualifications.</p>
            </section>
          )}

          {activePage === 'Account Settings' && (
            <section className={`mx-auto max-w-3xl rounded-2xl border p-6 sm:p-8 ${cardClass}`}>
              <h1 className="text-2xl font-bold">Account Settings</h1>
              <p className={`mt-2 text-sm ${mutedTextClass}`}>Manage the appearance of your ReadyForHiring workspace.</p>
              <div className="mt-7 flex items-center justify-between gap-4">
                <div>
                  <h2 className="font-semibold">Dark mode</h2>
                  <p className={`mt-1 text-sm ${mutedTextClass}`}>Change the appearance of the application.</p>
                </div>
                <button
                  type="button"
                  onClick={() => setTheme((current) => current === 'dark' ? 'light' : 'dark')}
                  className={`rounded-xl px-5 py-3 text-sm font-semibold ${isDark ? 'bg-blue-600 text-white' : 'bg-slate-200 text-slate-800'}`}
                >
                  {isDark ? 'Dark' : 'Light'}
                </button>
              </div>
              <div className={`mt-7 border-t pt-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                <p className="font-semibold">Signed in as</p>
                <p className={`mt-1 text-sm ${mutedTextClass}`}>{currentUser.email}</p>
              </div>
            </section>
          )}

          {activePage === 'Settings' && (

            <section className={`rounded-2xl border p-8 ${cardClass}`}>

              <h1 className="text-2xl font-bold">Settings</h1>



              <p className={`mt-2 ${mutedTextClass}`}>

                Customize your ReadyForHiring experience.

              </p>



              <div className="mt-7 flex items-center justify-between">

                <div>

                  <h2 className="font-semibold">Dark mode</h2>



                  <p className={`mt-1 text-sm ${mutedTextClass}`}>

                    Change the appearance of the application.

                  </p>

                </div>



                <button

                  type="button"

                  onClick={() =>

                    setTheme((current) =>

                      current === 'dark' ? 'light' : 'dark'

                    )

                  }

                  className={`rounded-xl px-5 py-3 text-sm font-semibold ${

                    isDark

                      ? 'bg-blue-600 text-white'

                      : 'bg-slate-200 text-slate-800'

                  }`}

                >

                  {isDark ? 'Dark' : 'Light'}

                </button>

              </div>

            </section>

          )}

        </main>

        {activePage !== 'AI Career Assistant' && (
          <div className="fixed bottom-5 right-5 z-[100] flex flex-col items-end gap-3">
            {isFloatingChatOpen && (
              <section
                className={`flex h-[min(620px,calc(100vh-120px))] w-[min(390px,calc(100vw-32px))] flex-col overflow-hidden rounded-2xl border shadow-2xl ${
                  isDark
                    ? 'border-slate-700 bg-slate-900 text-slate-100'
                    : 'border-slate-200 bg-white text-slate-900'
                }`}
                aria-label="ReadyForHiring instant assistant"
              >
                <header className="flex items-center justify-between gap-3 bg-blue-600 px-4 py-3 text-white">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-full bg-white/15 text-2xl">
                      ✧
                    </div>
                    <div>
                      <h2 className="text-sm font-bold">ReadyForHiring AI</h2>
                      <p className="text-xs text-blue-100">Ask me anything</p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setIsFloatingChatOpen(false)}
                    aria-label="Close chat"
                    className="rounded-lg px-3 py-2 text-lg leading-none transition hover:bg-white/15"
                  >
                    ×
                  </button>
                </header>

                <div
                  className={`flex-1 space-y-3 overflow-y-auto p-3 ${
                    isDark ? 'bg-slate-950/50' : 'bg-slate-50'
                  }`}
                  aria-live="polite"
                >
                  {chatHistoryLoading ? (
                    <p className={`py-8 text-center text-sm ${mutedTextClass}`}>
                      Loading your conversation...
                    </p>
                  ) : chatMessages.length === 0 ? (
                    <div className="px-2 py-8 text-center">
                      <div className="text-3xl text-blue-500">✧</div>
                      <p className="mt-3 text-sm font-semibold">How can I help you?</p>
                      <p className={`mt-2 text-xs leading-5 ${mutedTextClass}`}>
                        Ask about careers, studies, interviews, resumes, courses, or anything else.
                      </p>
                    </div>
                  ) : (
                    chatMessages.map((message) => (
                      <div
                        key={`floating-${message.id}`}
                        className={`flex ${
                          message.role === 'user' ? 'justify-end' : 'justify-start'
                        }`}
                      >
                        <div
                          className={`max-w-[88%] rounded-2xl px-3 py-2 ${
                            message.role === 'user'
                              ? 'rounded-br-md bg-blue-600 text-white'
                              : isDark
                                ? 'rounded-bl-md border border-slate-700 bg-slate-800'
                                : 'rounded-bl-md border border-slate-200 bg-white'
                          }`}
                        >
                          <div className="break-words text-sm leading-6">
                            {renderAssistantMarkdown(message.content, isDark)}
                          </div>
                        </div>
                      </div>
                    ))
                  )}

                  {chatLoading && (
                    <p className={`text-xs ${mutedTextClass}`}>
                      ReadyForHiring AI is thinking...
                    </p>
                  )}
                </div>

                {chatError && (
                  <p role="alert" className="bg-red-50 px-3 py-2 text-xs text-red-700">
                    {chatError}
                  </p>
                )}

                <form
                  onSubmit={handleSendChatMessage}
                  className={`border-t p-3 ${
                    isDark ? 'border-slate-700' : 'border-slate-200'
                  }`}
                >
                  <label htmlFor="floating-career-chat-input" className="sr-only">
                    Ask ReadyForHiring AI
                  </label>
                  <div className="flex items-end gap-2">
                    <textarea
                      id="floating-career-chat-input"
                      value={chatInput}
                      onChange={(event) => setChatInput(event.target.value)}
                      onKeyDown={(event) => {
                        if (event.key === 'Enter' && !event.shiftKey) {
                          event.preventDefault()
                          event.currentTarget.form.requestSubmit()
                        }
                      }}
                      maxLength={4000}
                      rows={2}
                      placeholder="Type your question..."
                      disabled={chatLoading || chatHistoryLoading}
                      className={`min-h-11 max-h-28 min-w-0 flex-1 resize-y rounded-xl border px-3 py-2 text-sm outline-none focus:border-blue-500 disabled:opacity-60 ${
                        isDark
                          ? 'border-slate-700 bg-slate-800 text-white placeholder:text-slate-400'
                          : 'border-slate-300 bg-white text-slate-900'
                      }`}
                    />
                    <button
                      type="submit"
                      disabled={!chatInput.trim() || chatLoading || chatHistoryLoading}
                      className="rounded-xl bg-blue-600 px-3 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Send
                    </button>
                  </div>
                  <p className={`mt-2 text-right text-[10px] ${mutedTextClass}`}>
                    Enter to send · Shift + Enter for a new line
                  </p>
                </form>
              </section>
            )}

            <button
              type="button"
              onClick={() => setIsFloatingChatOpen((open) => !open)}
              aria-label={isFloatingChatOpen ? 'Close ReadyForHiring AI chat' : 'Open ReadyForHiring AI chat'}
              aria-expanded={isFloatingChatOpen}
              className="flex h-14 w-14 items-center justify-center rounded-full border-4 border-white/80 bg-blue-600 text-3xl text-white shadow-xl transition hover:scale-105 hover:bg-blue-700 focus:outline-none focus:ring-4 focus:ring-blue-300"
              title="Ask ReadyForHiring AI"
            >
              {isFloatingChatOpen ? '×' : '✧'}
            </button>
          </div>
        )}


      </div>

    </div>

  )

}



export default App