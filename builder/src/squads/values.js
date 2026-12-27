export const Data = ({children}) => (
    <pre className="tw-m-0 long-text tw-overflow-auto tw-bg-gray-100 tw-p-2 tw-whitespace-pre-wrap tw-break-words">
        {children || "(empty)"}
    </pre>
)

/**
 * named values, as they were passed in the code
 */
export const Values = ({values}) => Object.entries(values).map(([name, value]) => (
    <div key={name}>
        <code className="tw-text-xs tw-text-blue-700">{name}</code>
        <Data>{value}</Data>
    </div>
))
