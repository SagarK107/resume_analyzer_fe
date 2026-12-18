import { useState, type FormEvent } from 'react'
import JobDescriptionInput from '../components/JobDescriptionInput'
import ResumeDropzone from '../components/ResumeDropzone'

function HomePage() {
  const [resume, setResume] = useState<File | null>(null)
  const [jobDescription, setJobDescription] = useState('')

  const canAnalyze = resume !== null && jobDescription.trim() !== ''

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    // Not connected yet: this will call the backend through lib/api/.
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-8">
      <form onSubmit={handleSubmit} className="flex flex-col gap-6">
        <div className="grid gap-6 md:grid-cols-2">
          <ResumeDropzone file={resume} onFileChange={setResume} />
          <JobDescriptionInput value={jobDescription} onChange={setJobDescription} />
        </div>

        <div className="flex flex-col items-center gap-2">
          <button
            type="submit"
            disabled={!canAnalyze}
            aria-describedby="analyze-hint"
            className="rounded-lg bg-green-700 px-6 py-3 font-semibold text-white hover:bg-green-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:bg-gray-400"
          >
            Analyze resume for this JD
          </button>
          {!canAnalyze && (
            <p id="analyze-hint" className="text-sm text-gray-600">
              Add a resume and a job description to continue.
            </p>
          )}
        </div>
      </form>
    </main>
  )
}

export default HomePage
