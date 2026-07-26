import ffmpeg
import os
from moviepy import VideoFileClip, CompositeVideoClip
from moviepy.video.tools.subtitles import SubtitlesClip
from moviepy.video.VideoClip import TextClip



def remap_subtitles(segments: list, highlights: list) -> list:
    """ 원본 타임스탬프 -> 편집 영상 타임스탬프로 변환"""
    remapped = []
    current_time = 0.0

    for highlight in highlights:
        h_start = highlight["start"]
        h_end = highlight['end']

        # 이 하이라이트 구간에 걸치는 자막 필터링
        for seg in segments:
            if seg['end'] <= h_start or seg['start'] >= h_end:
                continue

            # 구간 내로 클리핑
            new_start = max(seg["start"], h_start) - h_start + current_time
            new_end = min(seg["end"], h_end) - h_start + current_time

            if new_end - new_start < 0.3:
                continue

            remapped.append({
                "start": round(new_start, 2),
                "end": round(new_end, 2),
                "text": seg["text"]
            })

        current_time += h_end - h_start

    return remapped


def _to_srt_timestamp(seconds: float) -> str:
    total_ms = max(0, int(seconds * 1000))
    hours = total_ms // 3_600_000
    minutes = (total_ms % 3_600_000) // 60_000
    secs = (total_ms % 60_000) // 1000
    ms = total_ms % 1000
    return f"{hours:02}:{minutes:02}:{secs:02},{ms:03}"


def generate_srt(remapped: list, output_path: str = "output/subtitles.srt") -> str:
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        for idx, seg in enumerate(remapped, start=1):
            f.write(f"{idx}\n")
            f.write(f"{_to_srt_timestamp(seg['start'])} --> {_to_srt_timestamp(seg['end'])}\n")
            f.write(f"{seg['text']}\n\n")

    return output_path


def burn_subtitles(video_path: str, srt_path: str, output_path: str = "output/final_with_subtitles.mp4") -> str:
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

    def make_text_clip(txt):  # ← 이 함수 전체를 교체
        return TextClip(
            text=txt,
            font_size=28,
            color="white",
            stroke_color="black",
            stroke_width=2,
            font="/System/Library/Fonts/Supplemental/AppleGothic.ttf",
            method="label",
        )

    video = VideoFileClip(video_path)
    subtitles = SubtitlesClip(srt_path, make_textclip=make_text_clip)
    result = CompositeVideoClip([
        video,
        subtitles.with_position(("center", "bottom"))
    ])

    result.write_videofile(
        output_path,
        codec="libx264",
        audio_codec="aac",
        preset="veryfast",
        threads=8,
        logger=None,
    )
    video.close()
    result.close()

    return output_path