import whisper
import torch 

def extract_subtitles(video_path: str) -> list:
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model = whisper.load_model("small", device=device) 
    result = model.transcribe(video_path)

    segments = []
    for seg in result["segments"]:
        segments.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": seg['text'].strip()
        })

    return segments