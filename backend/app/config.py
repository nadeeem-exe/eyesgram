import os


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 25_000_000
MODEL_ID = os.getenv("EYESGRAM_MODEL_ID", "Organika/sdxl-detector")
MODEL_LOCAL_FILES_ONLY = os.getenv("EYESGRAM_MODEL_LOCAL_ONLY", "false").lower() in {
    "1",
    "true",
    "yes",
}
