import "../App.css";
import { useEffect, useMemo, useRef, useState } from 'react'
import {
  generateCareerRoadmap,
  getCareerRoadmapProgress,
  saveCareerRoadmapProgress,
} from '../lib/api'

function makeCareerId(title) {
  return String(title || 'career-roadmap')
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .slice(0, 150)
}

function countNodes(nodes = []) {
  return nodes.reduce(
    (total, node) => total + 1 + countNodes(node.children || []),
    0,
  )
}

function flattenNodes(nodes = []) {
  return nodes.flatMap((node) => [
    node,
    ...flattenNodes(node.children || []),
  ])
}

function categoryLabel(category) {
  const labels = {
    education: 'Education',
    skill: 'Skill',
    course: 'Course',
    exam: 'Exam',
    project: 'Project',
    experience: 'Experience',
    specialization: 'Specialization',
    career_step: 'Career step',
  }

  return labels[category] || 'Learning step'
}

function levelLabel(level) {
  return level ? level.charAt(0).toUpperCase() + level.slice(1) : 'Learning'
}

function RoadmapBranch({
  nodes,
  completedTopics,
  selectedTopic,
  onSelect,
  isDark,
  depth = 0,
}) {
  if (!nodes?.length) return null

  return (
    <div className={depth > 0 ? 'ml-4 border-l-2 border-dashed border-blue-500/30 pl-4 sm:ml-6 sm:pl-5' : 'space-y-3'}>
      {nodes.map((node) => {
        const isComplete = completedTopics.has(node.id)
        const isSelected = selectedTopic?.id === node.id

        return (
          <div key={node.id} className="space-y-3">
            <button
              type="button"
              onClick={() => onSelect(node)}
              aria-pressed={isSelected}
              className={`w-full rounded-xl border p-3 text-left transition sm:p-4 ${
                isSelected
                  ? 'border-blue-500 ring-2 ring-blue-500/30'
                  : isDark
                    ? 'border-slate-700 bg-slate-800/80 hover:border-blue-400'
                    : 'border-slate-200 bg-white hover:border-blue-400'
              }`}
            >
              <div className="flex items-start gap-3">
                <span
                  className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold ${
                    isComplete
                      ? 'bg-emerald-500 text-white'
                      : isDark
                        ? 'bg-slate-700 text-slate-200'
                        : 'bg-slate-100 text-slate-700'
                  }`}
                >
                  {isComplete ? '✓' : '•'}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold sm:text-base">
                    {node.title}
                  </span>
                  <span className="mt-2 flex flex-wrap gap-2">
                    <span className="rounded-full bg-blue-500/10 px-2 py-1 text-[10px] font-semibold text-blue-500">
                      {categoryLabel(node.category)}
                    </span>
                    <span className={`rounded-full px-2 py-1 text-[10px] font-semibold ${
                      isDark ? 'bg-slate-700 text-slate-300' : 'bg-slate-100 text-slate-600'
                    }`}>
                      {levelLabel(node.level)}
                    </span>
                    {isComplete && (
                      <span className="rounded-full bg-emerald-500/10 px-2 py-1 text-[10px] font-semibold text-emerald-500">
                        Completed
                      </span>
                    )}
                  </span>
                </span>
                <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                  Details
                </span>
              </div>
            </button>

            {node.children?.length > 0 && (
              <RoadmapBranch
                nodes={node.children}
                completedTopics={completedTopics}
                selectedTopic={selectedTopic}
                onSelect={onSelect}
                isDark={isDark}
                depth={depth + 1}
              />
            )}
          </div>
        )
      })}
    </div>
  )
}

export default function CareerRoadmap({
  career,
  onClose,
  initialCompletedTopics = [],
  onProgressChange,
  isDark = true,
}) {
  const initialCareerTitle =
    career?.title || career?.name || career?.career_title || ''
  const [careerQuery, setCareerQuery] = useState(initialCareerTitle)
  const [roadmapData, setRoadmapData] = useState(null)
  const [isGenerating, setIsGenerating] = useState(false)
  const [generationError, setGenerationError] = useState('')
  const [completedTopics, setCompletedTopics] = useState(
    () => new Set(initialCompletedTopics),
  )
  const [selectedTopic, setSelectedTopic] = useState(null)
  const [progressLoading, setProgressLoading] = useState(false)
  const [progressSaving, setProgressSaving] = useState(false)
  const [progressError, setProgressError] = useState('')
  const saveQueueRef = useRef(Promise.resolve())
  const pendingSavesRef = useRef(0)

  const careerTitle = roadmapData?.career_title || ''
  const careerId = useMemo(
    () => (careerTitle ? makeCareerId(careerTitle) : ''),
    [careerTitle],
  )
  const allNodes = useMemo(
    () => flattenNodes(roadmapData?.roadmap || []),
    [roadmapData],
  )
  const totalTopics = allNodes.length
  const completedCount = allNodes.filter((node) =>
    completedTopics.has(node.id),
  ).length
  const progress = totalTopics
    ? Math.round((completedCount / totalTopics) * 100)
    : 0

  useEffect(() => {
    if (!careerId) return undefined

    let cancelled = false
    setProgressLoading(true)
    setProgressError('')
    setSelectedTopic(null)

    getCareerRoadmapProgress(careerId)
      .then((data) => {
        if (cancelled) return
        const savedTopics = Array.isArray(data.completed_topics)
          ? data.completed_topics
          : []
        setCompletedTopics(new Set(savedTopics))
        onProgressChange?.(savedTopics)
      })
      .catch((error) => {
        if (cancelled) return
        setProgressError(
          error.message || 'Could not load saved roadmap progress.',
        )
        setCompletedTopics(new Set(initialCompletedTopics))
      })
      .finally(() => {
        if (!cancelled) setProgressLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [careerId])

  async function handleGenerate(event) {
    event.preventDefault()
    const query = careerQuery.trim()

    if (query.length < 2) {
      setGenerationError('Please enter a career name with at least 2 characters.')
      return
    }

    setIsGenerating(true)
    setGenerationError('')
    setProgressError('')
    setSelectedTopic(null)

    try {
      const result = await generateCareerRoadmap({ careerName: query })
      if (!result || !Array.isArray(result.roadmap) || result.roadmap.length === 0) {
        throw new Error('The AI returned an empty roadmap. Please try again.')
      }
      setCompletedTopics(new Set())
      setRoadmapData(result)
    } catch (error) {
      setGenerationError(
        error.message || 'Could not generate this roadmap. Please try again.',
      )
    } finally {
      setIsGenerating(false)
    }
  }

  function toggleTopic(topic) {
    if (!careerId || progressLoading || !topic?.id) return

    const next = new Set(completedTopics)
    if (next.has(topic.id)) next.delete(topic.id)
    else next.add(topic.id)

    const nextTopics = [...next]
    setCompletedTopics(next)
    setProgressError('')
    pendingSavesRef.current += 1
    setProgressSaving(true)

    // Queue writes so a slower earlier request cannot overwrite newer progress.
    saveQueueRef.current = saveQueueRef.current
      .catch(() => {})
      .then(() =>
        saveCareerRoadmapProgress({
          careerId,
          completedTopics: nextTopics,
        }),
      )
      .then((data) => {
        if (Array.isArray(data.completed_topics)) {
          onProgressChange?.(data.completed_topics)
        } else {
          onProgressChange?.(nextTopics)
        }
      })
      .catch((error) => {
        setProgressError(
          error.message || 'Could not save roadmap progress. Please try again.',
        )
      })
      .finally(() => {
        pendingSavesRef.current = Math.max(0, pendingSavesRef.current - 1)
        if (pendingSavesRef.current === 0) setProgressSaving(false)
      })
  }

  const surface = isDark
    ? 'border-slate-700 bg-slate-900 text-slate-100'
    : 'border-slate-200 bg-white text-slate-900'
  const muted = isDark ? 'text-slate-400' : 'text-slate-600'

  return (
    <section className={`rounded-3xl border p-4 shadow-xl sm:p-6 ${surface}`}>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-blue-500">
            ReadyForHiring · Career roadmap
          </p>
          <h2 className="mt-2 text-2xl font-bold sm:text-3xl">
            Build your career path
          </h2>
          <p className={`mt-2 max-w-2xl text-sm leading-6 ${muted}`}>
            Search any career to create a branching learning path, from beginner
            foundations to advanced skills and expert specializations.
          </p>
        </div>

        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className={`rounded-xl border px-4 py-2 text-sm font-semibold ${
              isDark
                ? 'border-slate-600 hover:bg-slate-800'
                : 'border-slate-300 hover:bg-slate-100'
            }`}
          >
            Close roadmap
          </button>
        )}
      </div>

      <form onSubmit={handleGenerate} className="mt-6 flex flex-col gap-3 sm:flex-row">
        <label htmlFor="career-roadmap-search" className="sr-only">
          Search a career
        </label>
        <input
          id="career-roadmap-search"
          type="search"
          value={careerQuery}
          onChange={(event) => setCareerQuery(event.target.value)}
          placeholder="Search a career, e.g. Software Engineer or Doctor"
          maxLength={150}
          className={`min-h-12 min-w-0 flex-1 rounded-xl border px-4 text-sm outline-none transition focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20 ${
            isDark
              ? 'border-slate-700 bg-slate-950 text-white placeholder:text-slate-500'
              : 'border-slate-300 bg-white text-slate-900 placeholder:text-slate-400'
          }`}
        />
        <button
          type="submit"
          disabled={isGenerating}
          className="min-h-12 rounded-xl bg-blue-600 px-6 py-3 text-sm font-bold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isGenerating ? 'Building roadmap…' : 'Generate roadmap'}
        </button>
      </form>

      {isGenerating && (
        <p className={`mt-4 text-sm ${muted}`} role="status">
          Creating your career pathway. This may take a few moments…
        </p>
      )}

      {generationError && (
        <p
          className="mt-4 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-500"
          role="alert"
        >
          {generationError}
        </p>
      )}

      {roadmapData && (
        <>
          <div className={`mt-6 rounded-2xl border p-4 sm:p-5 ${
            isDark ? 'border-slate-700 bg-slate-950/60' : 'border-slate-200 bg-slate-50'
          }`}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <p className="text-xs font-bold uppercase tracking-wider text-blue-500">
                  Your career pathway
                </p>
                <h3 className="mt-2 text-xl font-bold sm:text-2xl">
                  {roadmapData.career_title}
                </h3>
                <p className={`mt-2 text-sm leading-6 ${muted}`}>
                  {roadmapData.overview}
                </p>
                <div className={`mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs ${muted}`}>
                  {roadmapData.country && <span>Country: {roadmapData.country}</span>}
                  {roadmapData.estimated_duration && (
                    <span>Estimated duration: {roadmapData.estimated_duration}</span>
                  )}
                </div>
              </div>
              <span className="rounded-full bg-blue-500/10 px-3 py-1.5 text-xs font-bold text-blue-500">
                Beginner → Expert
              </span>
            </div>
          </div>

          <div className={`mt-5 rounded-2xl border p-4 ${
            isDark ? 'border-slate-700 bg-slate-950/60' : 'border-slate-200 bg-slate-50'
          }`}>
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-bold">Your learning progress</p>
                <p className={`mt-1 text-xs ${muted}`}>
                  {completedCount} of {totalTopics} roadmap steps completed
                </p>
              </div>
              <p className="text-2xl font-bold text-blue-500">{progress}%</p>
            </div>
            <div className={`mt-3 h-2 overflow-hidden rounded-full ${
              isDark ? 'bg-slate-800' : 'bg-slate-200'
            }`}>
              <div
                className="h-full rounded-full bg-blue-500 transition-all"
                style={{ width: `${progress}%` }}
              />
            </div>
            {(progressLoading || progressSaving) && (
              <p className={`mt-2 text-xs ${muted}`} role="status">
                {progressLoading ? 'Loading saved progress…' : 'Saving progress…'}
              </p>
            )}
            {progressError && (
              <p className="mt-3 text-sm text-red-500" role="alert">
                {progressError}
              </p>
            )}
          </div>

          {roadmapData.important_notes?.length > 0 && (
            <div className={`mt-5 rounded-2xl border p-4 ${
              isDark
                ? 'border-amber-500/30 bg-amber-500/5'
                : 'border-amber-300 bg-amber-50'
            }`}>
              <h4 className="text-sm font-bold">Important things to know</h4>
              <ul className={`mt-2 list-disc space-y-1 pl-5 text-sm leading-6 ${muted}`}>
                {roadmapData.important_notes.map((note, index) => (
                  <li key={`${index}-${note}`}>{note}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="mt-7 grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(260px,0.8fr)]">
            <div>
              <div className="mb-4">
                <h3 className="text-lg font-bold">Your roadmap tree</h3>
                <p className={`mt-1 text-xs leading-5 ${muted}`}>
                  Follow the branches in order. Select any topic to see its
                  details and mark it complete when you've learned it.
                </p>
              </div>
              <RoadmapBranch
                nodes={roadmapData.roadmap}
                completedTopics={completedTopics}
                selectedTopic={selectedTopic}
                onSelect={setSelectedTopic}
                isDark={isDark}
              />
            </div>

            <aside className={`h-fit rounded-2xl border p-5 ${
              isDark ? 'border-slate-700 bg-slate-950/60' : 'border-slate-200 bg-slate-50'
            }`}>
              {selectedTopic ? (
                <>
                  <p className="text-xs font-bold uppercase tracking-wider text-blue-500">
                    Topic details
                  </p>
                  <h4 className="mt-2 text-lg font-bold">
                    {selectedTopic.title}
                  </h4>
                  <p className={`mt-3 text-sm leading-6 ${muted}`}>
                    {selectedTopic.description}
                  </p>
                  <div className="mt-4 flex flex-wrap gap-2">
                    <span className="rounded-full bg-blue-500/10 px-2.5 py-1 text-xs font-semibold text-blue-500">
                      {categoryLabel(selectedTopic.category)}
                    </span>
                    <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                      isDark ? 'bg-slate-800 text-slate-300' : 'bg-slate-200 text-slate-700'
                    }`}>
                      {levelLabel(selectedTopic.level)}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleTopic(selectedTopic)}
                    disabled={progressLoading || !careerId}
                    className={`mt-5 w-full rounded-xl px-4 py-3 text-sm font-bold text-white transition disabled:cursor-not-allowed disabled:opacity-50 ${
                      completedTopics.has(selectedTopic.id)
                        ? 'bg-emerald-600 hover:bg-emerald-700'
                        : 'bg-blue-600 hover:bg-blue-700'
                    }`}
                  >
                    {completedTopics.has(selectedTopic.id)
                      ? 'Mark as not completed'
                      : 'Mark as completed'}
                  </button>
                </>
              ) : (
                <>
                  <p className="text-xs font-bold uppercase tracking-wider text-blue-500">
                    Explore your pathway
                  </p>
                  <h4 className="mt-2 text-lg font-bold">Select a roadmap topic</h4>
                  <p className={`mt-2 text-sm leading-6 ${muted}`}>
                    Choose any branch to read what it covers. You can track
                    your learning by marking topics complete.
                  </p>
                </>
              )}
            </aside>
          </div>

          <p className={`mt-6 text-xs leading-5 ${muted}`}>
            Your completed topics are saved to your ReadyForHiring account and
            restored when you generate this career roadmap again.
          </p>
        </>
      )}

      {!roadmapData && !isGenerating && !generationError && (
        <div className={`mt-6 rounded-2xl border border-dashed p-8 text-center ${
          isDark ? 'border-slate-700 bg-slate-950/30' : 'border-slate-300 bg-slate-50'
        }`}>
          <p className="text-lg font-bold">Your roadmap starts here</p>
          <p className={`mx-auto mt-2 max-w-lg text-sm leading-6 ${muted}`}>
            Enter a career above. We'll build a personalized learning tree
            with education, skills, courses, projects, and career milestones.
          </p>
        </div>
      )}
    </section>
  )
}
