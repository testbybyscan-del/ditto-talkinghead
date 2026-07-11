import os
import shutil
import subprocess
import uuid
import logging
from fastapi import FastAPI, File, UploadFile, HTTPException, Query, BackgroundTasks
from fastapi.responses import FileResponse
import uvicorn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Ditto Talking Head API",
    description="Synthesize talking head video from audio and source image",
    version="1.0.0"
)

MODES = {
    "pytorch": {
        "data_root": os.getenv("DATA_ROOT", "/app/checkpoints/ditto_pytorch"),
        "cfg_pkl": os.getenv("CFG_PKL", "/app/checkpoints/ditto_cfg/v0.4_hubert_cfg_pytorch.pkl")
    },
    "tensorrt": {
        "data_root": os.getenv("DATA_ROOT_TRT", "/app/checkpoints/ditto_trt_Ampere_Plus"),
        "cfg_pkl": os.getenv("CFG_PKL_TRT", "/app/checkpoints/ditto_cfg/v0.4_hubert_cfg_trt.pkl")
    }
}

TMP_DIR = "/tmp/ditto_api"
os.makedirs(TMP_DIR, exist_ok=True)

# Все популярные аудиоформаты
ALLOWED_AUDIO_EXT = {
    ".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac",
    ".wma", ".aiff", ".aif", ".opus", ".mp4", ".m4b"
}
ALLOWED_IMAGE_EXT = {".png", ".jpg", ".jpeg"}

def validate_file_extension(filename: str, allowed_extensions: set) -> bool:
    return any(filename.lower().endswith(ext) for ext in allowed_extensions)

def cleanup_files(paths: list):
    for path in paths:
        try:
            if os.path.exists(path):
                os.remove(path)
                logger.info(f"Deleted temporary file: {path}")
        except Exception as e:
            logger.warning(f"Failed to delete {path}: {e}")

@app.post("/generate")
async def generate_video(
    background_tasks: BackgroundTasks,
    audio: UploadFile = File(..., description="Audio file (WAV, MP3, M4A, AAC, OGG, FLAC, WMA, AIFF, OPUS)"),
    image: UploadFile = File(..., description="Source image (PNG/JPG)"),
    mode: str = Query("pytorch", enum=list(MODES.keys()), description="Inference mode: pytorch or tensorrt")
):
    if not validate_file_extension(audio.filename, ALLOWED_AUDIO_EXT):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXT))}"
        )
    if not validate_file_extension(image.filename, ALLOWED_IMAGE_EXT):
        raise HTTPException(
            status_code=400,
            detail=f"Image must be PNG or JPG, got {image.filename}"
        )

    request_id = str(uuid.uuid4())
    audio_ext = os.path.splitext(audio.filename)[1] or ".wav"
    audio_path = os.path.join(TMP_DIR, f"{request_id}_audio{audio_ext}")
    image_ext = os.path.splitext(image.filename)[1] or ".png"
    image_path = os.path.join(TMP_DIR, f"{request_id}_image{image_ext}")
    output_path = os.path.join(TMP_DIR, f"{request_id}_result.mp4")
    temp_files = [audio_path, image_path, output_path]

    try:
        with open(audio_path, "wb") as f:
            shutil.copyfileobj(audio.file, f)
        with open(image_path, "wb") as f:
            shutil.copyfileobj(image.file, f)

        cfg = MODES.get(mode)
        if not cfg:
            raise HTTPException(status_code=400, detail=f"Unknown mode: {mode}")

        cmd = [
            "python", "inference.py",
            "--data_root", cfg["data_root"],
            "--cfg_pkl", cfg["cfg_pkl"],
            "--audio_path", audio_path,
            "--source_path", image_path,
            "--output_path", output_path
        ]

        logger.info(f"Request {request_id}: starting inference with mode {mode}, audio: {audio.filename}")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

        if result.returncode != 0:
            logger.error(f"Request {request_id}: inference failed with code {result.returncode}")
            stderr = result.stderr
            if "cannot unpack non-iterable NoneType object" in stderr:
                raise HTTPException(
                    status_code=400,
                    detail="No face detected in the source image. Please use a clear frontal face photo."
                )
            raise HTTPException(
                status_code=500,
                detail=f"Inference error (code {result.returncode}): {stderr[:500]}"
            )

        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            raise HTTPException(status_code=500, detail="Output video file is empty or missing")

        background_tasks.add_task(cleanup_files, temp_files)
        return FileResponse(
            output_path,
            media_type="video/mp4",
            filename=f"result_{request_id}.mp4"
        )

    except subprocess.TimeoutExpired:
        logger.error(f"Request {request_id}: timed out after 600 seconds")
        background_tasks.add_task(cleanup_files, temp_files)
        raise HTTPException(status_code=504, detail="Inference timed out (10 minutes)")

    except HTTPException:
        background_tasks.add_task(cleanup_files, temp_files)
        raise

    except Exception as e:
        logger.exception(f"Request {request_id}: unexpected error")
        background_tasks.add_task(cleanup_files, temp_files)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)[:200]}")

@app.get("/health")
async def health_check():
    return {"status": "ok", "mode": os.getenv("MODE", "pytorch")}

@app.get("/modes")
async def get_modes():
    return {"modes": list(MODES.keys())}

if __name__ == "__main__":
    uvicorn.run("api:app", host="0.0.0.0", port=8000, log_level="info")
