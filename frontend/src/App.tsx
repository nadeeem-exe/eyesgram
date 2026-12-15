import { useEffect, useRef, useState } from "react"
import type { ReactNode } from "react"
import { motion, useReducedMotion } from "framer-motion"
import {
  AlertTriangle,
  ArrowDownToLine,
  ArrowUpRight,
  Check,
  ChevronDown,
  FileImage,
  Fingerprint,
  Image as ImageIcon,
  LoaderCircle,
  LockKeyhole,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react"
import type { AnalysisResult } from "./types"

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000"
const MAX_FILE_BYTES = 10 * 1024 * 1024
const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"]

function formatPercent(score: number) {
  return `${Math.round(score * 100)}%`
}

function App() {
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState("")
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState("")
  const [showAllMetadata, setShowAllMetadata] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [heatmapOpacity, setHeatmapOpacity] = useState(55)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!file) {
      setPreviewUrl("")
      return
    }
    const url = URL.createObjectURL(file)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function chooseFile(nextFile?: File) {
    if (!nextFile) return
    const extension = nextFile.name.split(".").pop()?.toLowerCase()
    const validExtension = ["jpg", "jpeg", "png", "webp"].includes(extension ?? "")
    if (!ACCEPTED_TYPES.includes(nextFile.type) && !validExtension) {
      setError("Choose a JPG, PNG, or WEBP image.")
      return
    }
    if (nextFile.size > MAX_FILE_BYTES) {
      setError("That file is over the 10 MB limit.")
      return
    }
    setError("")
    setResult(null)
    setFile(nextFile)
    if (inputRef.current) inputRef.current.value = ""
  }

  async function analyzeImage() {
    if (!file || busy) return
    setBusy(true)
    setError("")
    const body = new FormData()
    body.append("file", file)
    try {
      const response = await fetch(`${API_URL}/api/analyze`, { method: "POST", body })
      const payload = await response.json()
      if (!response.ok) {
        throw new Error(payload.detail ?? "Analysis could not be completed.")
      }
      setResult(payload as AnalysisResult)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not connect to the local analysis server.")
    } finally {
      setBusy(false)
    }
  }

  async function downloadReport() {
    if (!result || downloading) return
    setDownloading(true)
    setError("")
    const {
      analysis_id, filename, analyzed_at, model_id, image, ai_score, real_score,
      classification, metadata, software_flags, c2pa, hashes, limitations,
      heatmap_method, heatmap_report_preview,
    } = result
    try {
      const response = await fetch(`${API_URL}/api/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          analysis_id, filename, analyzed_at, model_id, image, ai_score, real_score,
          classification, metadata, software_flags, c2pa, hashes, limitations,
          heatmap_method, heatmap_report_preview,
        }),
      })
      if (!response.ok) {
        const payload = await response.json()
        throw new Error(payload.detail ?? "The report could not be generated.")
      }
      const pdfUrl = URL.createObjectURL(await response.blob())
      const link = document.createElement("a")
      link.href = pdfUrl
      link.download = `analysis-${analysis_id}.pdf`
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(pdfUrl), 1000)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not generate the report.")
    } finally {
      setDownloading(false)
    }
  }

  const isInconclusive = result?.classification === "Inconclusive"
  const metadataEntries = Object.entries(result?.metadata ?? {})
  const visibleMetadata = showAllMetadata ? metadataEntries : metadataEntries.slice(0, 6)

  return (
    <div className="min-h-screen bg-ink text-white">
      <header className="border-b border-white/[0.07]">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-5 sm:px-8">
          <a className="flex items-center gap-3" href="#" aria-label="AI Image Detector home">
            <span className="brand-mark"><ScanSearch size={20} strokeWidth={1.7} /></span>
            <span className="text-sm font-bold tracking-[0.14em]">NOIRLENS<span className="text-crimson">.</span></span>
          </a>
          <div className="flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3 py-1.5 text-[11px] text-white/55">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            LOCAL ANALYSIS
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 pb-20 pt-12 sm:px-8 sm:pt-16">
        <section className="mb-10 max-w-3xl">
          <div className="eyebrow mb-4"><span /> IMAGE FORENSICS / 001</div>
          <h1 className="font-display text-4xl font-semibold leading-[1.08] tracking-tight sm:text-6xl">
            What are we <span className="text-crimson">looking at?</span>
          </h1>
          <p className="mt-5 max-w-2xl text-sm leading-7 text-white/50 sm:text-base">
            An estimate, not a verdict. Inspect an image with a local AI detector, metadata clues,
            and Content Credentials — without sending it to an image-analysis service.
          </p>
        </section>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.08fr)_minmax(380px,0.92fr)]">
          <section className="panel-card p-5 sm:p-7">
            <div className="mb-5 flex items-center justify-between">
              <div>
                <p className="section-label">01 / SOURCE IMAGE</p>
                <h2 className="mt-2 text-lg font-medium">Add an image to inspect</h2>
              </div>
              <div className="icon-tile"><FileImage size={19} /></div>
            </div>

            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault()
                setDragging(false)
                chooseFile(event.dataTransfer.files[0])
              }}
              className={`upload-zone relative flex min-h-[310px] w-full flex-col items-center justify-center overflow-hidden rounded-xl border px-5 text-center transition ${
                dragging ? "border-crimson bg-crimson/[0.08]" : "border-white/10 hover:border-white/25"
              }`}
            >
              <input
                ref={inputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                className="hidden"
                onChange={(event) => chooseFile(event.target.files?.[0])}
              />
              {previewUrl ? (
                <>
                  <img className="absolute inset-0 h-full w-full object-contain p-4" src={previewUrl} alt="Selected image preview" />
                  <span className="absolute bottom-3 left-3 right-3 truncate rounded-md bg-black/75 px-3 py-2 text-left text-xs text-white/80">
                    {file?.name} · {((file?.size ?? 0) / 1024 / 1024).toFixed(2)} MB
                  </span>
                  <span className="absolute right-3 top-3 rounded-full bg-black/70 p-2 text-white/65"><ImageIcon size={16} /></span>
                </>
              ) : (
                <>
                  <span className="mb-5 flex h-14 w-14 items-center justify-center rounded-full border border-crimson/30 bg-crimson/[0.08] text-crimson">
                    <Upload size={21} strokeWidth={1.6} />
                  </span>
                  <span className="text-sm font-medium">Drop an image here, or <span className="text-crimson">browse files</span></span>
                  <span className="mt-2 text-xs text-white/35">JPG · PNG · WEBP</span>
                  <span className="mt-5 rounded-full border border-white/10 px-3 py-1 text-[10px] tracking-wide text-white/40">MAX FILE SIZE · 10 MB</span>
                </>
              )}
            </button>

            <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
              <span className="flex items-center gap-2 text-xs text-white/40"><LockKeyhole size={13} /> Image stays on this machine</span>
              {file && (
                <button className="text-xs text-white/40 hover:text-white" onClick={() => { setFile(null); setResult(null); setError("") }}>
                  Remove image
                </button>
              )}
            </div>
            {error && (
              <div role="alert" className="mt-4 flex items-start gap-2 rounded-lg border border-crimson/30 bg-crimson/[0.08] p-3 text-sm text-red-200">
                <X size={16} className="mt-0.5 shrink-0" /> {error}
              </div>
            )}
            <button
              className="primary-button mt-6 flex w-full items-center justify-center gap-2 rounded-lg px-4 py-3.5 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-40"
              disabled={!file || busy}
              onClick={analyzeImage}
            >
              {busy ? <><LoaderCircle size={16} className="animate-spin" /> Analyzing locally…</> : <><ScanSearch size={16} /> Analyze image <ArrowUpRight size={15} /></>}
            </button>
            <p className="mt-3 text-center text-[11px] text-white/30">Model weights may be downloaded on first run; uploaded images are never sent to Hugging Face.</p>
          </section>

          <section className="panel-card min-h-[460px] p-5 sm:p-7">
            <div className="mb-6 flex items-center justify-between">
              <div>
                <p className="section-label">02 / ANALYSIS</p>
                <h2 className="mt-2 text-lg font-medium">Signals &amp; evidence</h2>
              </div>
              <div className="icon-tile"><Fingerprint size={19} /></div>
            </div>
            {!result ? (
              <div className="flex min-h-[340px] flex-col items-center justify-center rounded-xl border border-dashed border-white/[0.09] px-6 text-center">
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-white/[0.04] text-white/30"><ScanSearch size={20} /></div>
                <p className="text-sm text-white/55">Your analysis will appear here</p>
                <p className="mt-2 max-w-xs text-xs leading-5 text-white/30">The result combines a model estimate with image metadata and editing clues.</p>
              </div>
            ) : (
              <div className="space-y-5">
                <div className={`rounded-xl border p-4 ${isInconclusive ? "border-amber-400/25 bg-amber-400/[0.06]" : "border-crimson/25 bg-crimson/[0.06]"}`}>
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${isInconclusive ? "bg-amber-400/10 text-amber-300" : "bg-crimson/10 text-crimson"}`}>
                        {isInconclusive ? <AlertTriangle size={18} /> : <ScanSearch size={18} />}
                      </span>
                      <div><p className="text-[10px] tracking-[0.15em] text-white/40">MODEL ESTIMATE</p><p className="mt-1 font-semibold">{result.classification}</p></div>
                    </div>
                    <span className="text-xs text-white/40">{result.image.width} × {result.image.height}</span>
                  </div>
                </div>
                <div className="grid grid-cols-[116px_minmax(0,1fr)] items-center gap-4 sm:grid-cols-[132px_minmax(0,1fr)]">
                  <ScoreGauge score={result.ai_score} />
                  <div className="space-y-4">
                    <ScoreBar label="Likely real" score={result.real_score} tone="neutral" />
                  </div>
                </div>
                <div className="rounded-lg border border-white/[0.07] bg-black/20 p-3 text-[11px] leading-5 text-white/40">
                  {result.classification === "Inconclusive"
                    ? "The AI score falls in the 40–60% inconclusive range."
                    : "Scores are model confidence estimates, not probabilities of truth or authenticity."}
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <EvidenceTile icon={<ShieldCheck size={15} />} label="CONTENT CREDENTIALS" value={!result.c2pa.available ? "Unavailable" : result.c2pa.has_manifest ? "Manifest found" : result.c2pa.status === "none found" ? "None found" : "Could not verify"} positive={result.c2pa.has_manifest} />
                  <EvidenceTile icon={<ImageIcon size={15} />} label="EXIF METADATA" value={result.exif_present ? `${metadataEntries.length} fields` : "Not present"} positive={result.exif_present} />
                </div>
                {result.software_flags.length > 0 && (
                  <div className="rounded-lg border border-amber-400/20 bg-amber-400/[0.05] p-3">
                    <p className="mb-2 flex items-center gap-2 text-[10px] font-semibold tracking-wider text-amber-200"><ShieldAlert size={14} /> AI SOFTWARE TAG</p>
                    {result.software_flags.map((flag) => <p key={flag} className="text-xs leading-5 text-white/55">{flag}</p>)}
                  </div>
                )}
              </div>
            )}
          </section>
        </div>

        {result && (
          <>
          <section className="panel-card mt-6 p-5 sm:p-7">
            <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="section-label">03 / MODEL INTERPRETATION</p>
                <h2 className="mt-2 text-lg font-medium">Sensitivity heatmap</h2>
                <p className="mt-2 max-w-2xl text-xs leading-5 text-white/40">
                  {result.heatmap_note} Method: {result.heatmap_method}.
                </p>
              </div>
              <label className="w-full max-w-56 text-xs text-white/55">
                <span className="mb-2 flex justify-between">
                  <span>Overlay opacity</span><span>{heatmapOpacity}%</span>
                </span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={heatmapOpacity}
                  aria-label="Heatmap overlay opacity"
                  onChange={(event) => setHeatmapOpacity(Number(event.target.value))}
                  className="w-full accent-crimson"
                />
              </label>
            </div>
            <div className="relative mx-auto flex max-h-[500px] w-full items-center justify-center overflow-hidden rounded-lg bg-black">
              <img src={previewUrl} alt="Analyzed original image" className="max-h-[500px] max-w-full object-contain" />
              <img
                src={`data:image/png;base64,${result.heatmap_preview}`}
                alt="Model sensitivity heatmap overlay"
                className="pointer-events-none absolute inset-0 h-full w-full object-contain"
                style={{ opacity: heatmapOpacity / 100 }}
              />
            </div>
            <p className="mt-3 text-[11px] leading-5 text-white/35">
              {result.heatmap_method === "Grad-CAM"
                ? "Grad-CAM highlights image features that influenced the model's class score."
                : "Occlusion sensitivity highlights regions where masking changes the model's AI score."}
              {" "}Highlighted regions are an interpretation clue, not proof.
            </p>
          </section>

          <section className="mt-6 grid gap-6 lg:grid-cols-2">
            <div className="panel-card p-5 sm:p-7">
              <div className="mb-5 flex items-center justify-between">
                <div><p className="section-label">04 / IMAGE INTEGRITY</p><h2 className="mt-2 text-lg font-medium">Error Level Analysis</h2></div>
                <span className="rounded-full border border-amber-300/20 px-2.5 py-1 text-[9px] font-medium tracking-wider text-amber-200/75">EDITING CLUE ONLY</span>
              </div>
              <img src={`data:image/webp;base64,${result.ela_preview}`} alt="Error Level Analysis visualization" className="max-h-80 w-full rounded-lg bg-black object-contain" />
              <p className="mt-3 text-xs leading-5 text-white/40">Bright areas can suggest different compression or editing. This view cannot determine whether an image is authentic or AI-generated.</p>
            </div>

            <div className="panel-card p-5 sm:p-7">
              <div className="mb-5 flex items-center justify-between gap-3">
                <div><p className="section-label">05 / FILE DETAILS</p><h2 className="mt-2 text-lg font-medium">Metadata &amp; fingerprints</h2></div>
                <button onClick={downloadReport} disabled={downloading} className="flex shrink-0 items-center gap-2 rounded-md border border-white/10 px-3 py-2 text-[11px] text-white/65 transition hover:border-crimson/40 hover:text-white disabled:opacity-40">
                  {downloading ? <LoaderCircle size={14} className="animate-spin" /> : <ArrowDownToLine size={14} />}
                  {downloading ? "Preparing…" : "PDF report"}
                </button>
              </div>
              <div className="mb-5 flex items-center justify-between border-b border-white/[0.07] pb-3 text-xs">
                <span className="text-white/40">Format</span><span>{result.image.format} <span className="text-white/40">· {result.filename}</span></span>
              </div>
              <div className="mb-5 flex items-center justify-between border-b border-white/[0.07] pb-3 text-xs">
                <span className="text-white/40">Detector model</span><span className="max-w-[65%] truncate font-mono text-[10px]">{result.model_id}</span>
              </div>
              <div className="mb-5 space-y-3">
                <HashRow label="SHA-256" value={result.hashes.sha256} />
                <HashRow label="MD5" value={result.hashes.md5} />
              </div>
              <div className="border-t border-white/[0.07] pt-4">
                <div className="mb-3 flex items-center justify-between"><p className="section-label">EXIF FIELDS</p><span className="text-[10px] text-white/35">{metadataEntries.length} found</span></div>
                {metadataEntries.length ? (
                  <div className="space-y-2">
                    {visibleMetadata.map(([key, value]) => <MetadataRow key={key} label={key} value={value} />)}
                    {metadataEntries.length > 6 && (
                      <button onClick={() => setShowAllMetadata((shown) => !shown)} className="flex items-center gap-1 pt-1 text-[11px] text-crimson">
                        {showAllMetadata ? "Show fewer" : `Show all ${metadataEntries.length} fields`} <ChevronDown size={13} className={showAllMetadata ? "rotate-180" : ""} />
                      </button>
                    )}
                  </div>
                ) : <p className="text-xs leading-5 text-white/35">No EXIF metadata found. Missing metadata alone is not evidence that an image is AI-generated.</p>}
              </div>
              <div className="mt-5 rounded-lg border border-white/[0.07] p-3">
                <p className="text-[10px] font-semibold tracking-wider text-white/45">C2PA CONTENT CREDENTIALS</p>
                <p className="mt-1 text-xs text-white/65">{result.c2pa.status}</p>
                <p className="mt-1 text-[11px] leading-5 text-white/35">{result.c2pa.details}</p>
              </div>
            </div>
          </section>
          </>
        )}

        <section className="mt-8 rounded-xl border border-white/[0.07] bg-white/[0.02] p-5 sm:p-6">
          <div className="flex gap-3">
            <AlertTriangle className="mt-0.5 shrink-0 text-amber-200/60" size={17} />
            <div>
              <p className="text-xs font-semibold tracking-wide text-white/70">Treat this result as a clue, not proof.</p>
              <p className="mt-2 max-w-4xl text-xs leading-6 text-white/40">
                AI detectors can misclassify images. EXIF metadata can be missing or altered, and ELA only highlights compression differences.
                C2PA credentials describe provenance; they do not prove that an image depicts the truth.
              </p>
            </div>
          </div>
        </section>
      </main>
      <footer className="border-t border-white/[0.07]">
        <div className="mx-auto flex max-w-7xl flex-col gap-2 px-5 py-5 text-[10px] text-white/25 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>NOIRLENS / IMAGE FORENSICS</span>
          <span>LOCAL INFERENCE · NO IMAGE UPLOADS TO THIRD-PARTY SERVICES</span>
        </div>
      </footer>
    </div>
  )
}

function ScoreGauge({ score }: { score: number }) {
  const shouldReduceMotion = useReducedMotion()
  const normalizedScore = Math.min(1, Math.max(0, score))
  const radius = 47
  const circumference = 2 * Math.PI * radius

  return (
    <figure className="flex flex-col items-center gap-2">
      <div
        role="img"
        aria-label={`AI probability ${formatPercent(score)}. Model confidence estimate.`}
        className="relative h-28 w-28 sm:h-32 sm:w-32"
      >
        <svg viewBox="0 0 120 120" className="h-full w-full" aria-hidden="true">
          <circle
            cx="60"
            cy="60"
            r={radius}
            fill="none"
            stroke="rgba(255,255,255,0.09)"
            strokeWidth="7"
          />
          <motion.circle
            cx="60"
            cy="60"
            r={radius}
            fill="none"
            stroke="#e50914"
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            initial={shouldReduceMotion ? false : { strokeDashoffset: circumference }}
            animate={{ strokeDashoffset: circumference * (1 - normalizedScore) }}
            transition={{
              duration: shouldReduceMotion ? 0 : 1,
              ease: "easeOut",
            }}
            transform="rotate(-90 60 60)"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="font-mono text-2xl font-semibold tabular-nums text-[#f5f5f5] sm:text-3xl">
            {formatPercent(score)}
          </span>
          <span className="mt-1 text-[9px] tracking-[0.14em] text-white/40">AI SCORE</span>
        </div>
      </div>
      <figcaption className="text-[10px] text-white/45">AI probability estimate</figcaption>
    </figure>
  )
}

function ScoreBar({ label, score, tone }: { label: string; score: number; tone: "red" | "neutral" }) {
  return (
    <div>
      <div className="mb-2 flex justify-between text-xs"><span className="text-white/60">{label}</span><span className="font-medium tabular-nums">{formatPercent(score)}</span></div>
      <div className="h-1.5 overflow-hidden rounded-full bg-white/[0.08]">
        <div className={`h-full rounded-full transition-all duration-700 ${tone === "red" ? "bg-crimson" : "bg-white/55"}`} style={{ width: formatPercent(score) }} />
      </div>
    </div>
  )
}

function EvidenceTile({ icon, label, value, positive }: { icon: ReactNode; label: string; value: string; positive: boolean }) {
  return (
    <div className="rounded-lg border border-white/[0.07] bg-black/20 p-3">
      <div className="flex items-center gap-1.5 text-[9px] tracking-wider text-white/35">{icon}{label}</div>
      <div className={`mt-2 flex items-center gap-1.5 text-xs ${positive ? "text-emerald-200/80" : "text-white/55"}`}>
        {positive ? <Check size={13} /> : <X size={13} />}{value}
      </div>
    </div>
  )
}

function HashRow({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="mb-1 text-[9px] tracking-wider text-white/35">{label}</p>
      <p className="break-all font-mono text-[10px] leading-4 text-white/60">{value}</p>
    </div>
  )
}

function MetadataRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[minmax(90px,0.35fr)_1fr] gap-3 text-[11px]">
      <span className="text-white/35">{label}</span><span className="break-all text-white/65">{value}</span>
    </div>
  )
}

export default App
