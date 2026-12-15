export type AnalysisResult = {
  analysis_id: string
  filename: string
  analyzed_at: string
  model_id: string
  image: { format: string; width: number; height: number }
  ai_score: number
  real_score: number
  classification: "AI-generated" | "Likely real" | "Inconclusive" | string
  metadata: Record<string, string>
  exif_present: boolean
  software_flags: string[]
  c2pa: {
    available: boolean
    has_manifest: boolean
    status: string
    details: string
  }
  hashes: { sha256: string; md5: string }
  ela_preview: string
  limitations: string[]
}
