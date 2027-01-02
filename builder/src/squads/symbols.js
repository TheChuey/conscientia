// index.js sets the global React after the imports have run, and the symbols below are made during them
import React from "react"

import { BookOutlined, CodeOutlined, CrownOutlined, DatabaseOutlined, FileAddOutlined, HistoryOutlined, FilePdfOutlined, FileSearchOutlined, 
            FileTextOutlined, FilterOutlined, FormOutlined, GlobalOutlined, InboxOutlined, LinkOutlined, OrderedListOutlined, PlayCircleOutlined, PythonOutlined, QuestionCircleOutlined, ReadOutlined, RobotOutlined, 
            SafetyOutlined, SaveOutlined, SearchOutlined, SolutionOutlined, SwapOutlined, ToolOutlined, WarningOutlined } from "@ant-design/icons"

// What one part or step does. A part or step that is not listed gets the symbol of its kind.
const FUNCTION_ICONS = {
    "web-searcher": <SearchOutlined />,
    "link-collector": <LinkOutlined />,
    "url-picker": <FilterOutlined />,
    "knowledge-searcher": <DatabaseOutlined />,
    "file-finder": <FileSearchOutlined />,
    "page-reader": <ReadOutlined />,
    "pdf-reader": <FilePdfOutlined />,
    "knowledge-doc-reader": <BookOutlined />,
    "file-reader": <FileTextOutlined />,
    "code-reviewer": <CodeOutlined />,
    "command-runner": <PlayCircleOutlined />,
    "questionnaire": <QuestionCircleOutlined />,
    "rag-retriever": <DatabaseOutlined />,
    "save-file": <SaveOutlined />,
    "execute-search-queries": <SearchOutlined />,
    "fetch-and-parse-url": <GlobalOutlined />,
    "clean-web-page": <ReadOutlined />,
    "parse-pdf-document": <FilePdfOutlined />,
    "chunk-passages": <OrderedListOutlined />,
    "create-file": <FileAddOutlined />,
    "read-and-inspect-file": <FileTextOutlined />,
    "read-document": <FileSearchOutlined />,
    "append-log-entry": <FormOutlined />,
    "archive-delete-file": <InboxOutlined />,
    "knowledge-index": <DatabaseOutlined />,
    "contract-validator": <SwapOutlined />,
    "check-evidence": <SafetyOutlined />,
    "assemble-deliverable": <SolutionOutlined />
}

// a part is both: code that lists the options, and a model that chooses
const PART_ICON = <span className="tw-whitespace-nowrap" data-part-symbol><PythonOutlined />+<RobotOutlined /></span>

export const KIND_ICONS = {
    lead: <CrownOutlined />, part: PART_ICON, step: <PythonOutlined />, agent: <RobotOutlined />, 
    tool: <ToolOutlined />, memory: <HistoryOutlined />, buffer: <InboxOutlined />, missing: <WarningOutlined />
}

export const KIND_NAMES = {part: "Part", step: "Step", agent: "Agent", missing: "Not found"}

// how each kind does its work: only parts and agents have a prompt
export const KIND_NOTES = {part: "code and an agent", step: "code, no prompt", agent: "your own prompt"}

export const functionIcon = (kind, id) => (kind !== "tool" && FUNCTION_ICONS[id]) || KIND_ICONS[kind]

const PROMPT = {tab: "prompt", label: "Prompt"}
const CODE = {tab: "code", label: "Code"}
const IN = {tab: "in", label: "In"}
const OUT = {tab: "out", label: "Out"}

export const BOX_BUTTONS = {
    lead: [{tab: "description", label: "Description"}, {tab: "steps", label: "Steps"}],
    part: [PROMPT, IN, OUT],
    step: [CODE, IN, OUT],
    agent: [PROMPT, IN, OUT],
    missing: []
}
