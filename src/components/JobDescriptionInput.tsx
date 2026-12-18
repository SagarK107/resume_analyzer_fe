type Props = {
  value: string
  onChange: (value: string) => void
}

function JobDescriptionInput({ value, onChange }: Props) {
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor="job-description" className="text-lg font-semibold">
        Job description
      </label>
      <textarea
        id="job-description"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Enter the job description"
        className="min-h-64 w-full resize-y rounded-lg border border-gray-300 bg-white p-3 focus:border-green-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-green-700"
      />
    </div>
  )
}

export default JobDescriptionInput
