import { useState } from 'react'
import { ErrorCode, useDropzone, type FileRejection } from 'react-dropzone'

const MAX_SIZE_MB = 5

const ACCEPTED_TYPES = {
  'application/pdf': ['.pdf'],
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'],
}

type Props = {
  file: File | null
  onFileChange: (file: File | null) => void
}

function rejectionMessage(rejection: FileRejection): string {
  const code = rejection.errors[0]?.code
  if (code === ErrorCode.FileTooLarge) return `That file is over ${MAX_SIZE_MB} MB.`
  if (code === ErrorCode.FileInvalidType) return 'Only PDF and DOCX files are supported.'
  if (code === ErrorCode.TooManyFiles) return 'Please upload one file.'
  return 'That file could not be used.'
}

function ResumeDropzone({ file, onFileChange }: Props) {
  const [error, setError] = useState<string | null>(null)

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: ACCEPTED_TYPES,
    maxFiles: 1,
    multiple: false,
    maxSize: MAX_SIZE_MB * 1024 * 1024,
    onDrop: (accepted, rejected) => {
      if (rejected.length > 0) {
        setError(rejectionMessage(rejected[0]))
        return
      }
      setError(null)
      onFileChange(accepted[0] ?? null)
    },
  })

  return (
    <div className="flex flex-col gap-2">
      <h2 className="text-lg font-semibold">Resume</h2>
      <div
        {...getRootProps({
          role: 'button',
          'aria-label': 'Upload resume. Drop a PDF or DOCX file, or press Enter to browse.',
          'aria-describedby': error ? 'resume-error' : undefined,
        })}
        className={`flex min-h-64 cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-6 text-center transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-green-700 focus-visible:ring-offset-2 ${
          isDragActive ? 'border-green-700 bg-green-50' : 'border-gray-300 bg-white hover:border-gray-400'
        }`}
      >
        <input {...getInputProps()} />
        {isDragActive ? (
          <p className="font-medium">Drop the file here</p>
        ) : (
          <>
            <p className="font-medium">Drag and drop your resume here</p>
            <p className="text-sm text-gray-600">or click to browse. PDF or DOCX, up to {MAX_SIZE_MB} MB.</p>
          </>
        )}
      </div>

      {file && (
        <div className="flex items-center justify-between gap-2 rounded-md border border-gray-200 bg-white px-3 py-2 text-sm">
          <span className="truncate">
            Selected: <span className="font-medium">{file.name}</span>
          </span>
          <button
            type="button"
            onClick={() => onFileChange(null)}
            className="shrink-0 rounded px-2 py-1 text-gray-700 underline hover:text-gray-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-green-700"
          >
            Remove
          </button>
        </div>
      )}

      {error && (
        <p id="resume-error" role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  )
}

export default ResumeDropzone
