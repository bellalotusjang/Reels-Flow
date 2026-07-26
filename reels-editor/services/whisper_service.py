import os
import ffmpeg
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI()

# 긴 오디오를 통째로 넣으면 Whisper가 환각 루프에 빠지므로 조각내서 전사
CHUNK_SECONDS = 120


def _transcribe_chunk(audio_path: str, offset: float, duration: float, initial_prompt: str) -> list:
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        chunk_path = tmp.name

    (
        ffmpeg
        .input(audio_path, ss=offset, t=duration)
        .output(chunk_path, format="mp3", audio_bitrate="64k")
        .overwrite_output()
        .run(quiet=True)
    )

    try:
        with open(chunk_path, "rb") as f:
            result = client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                response_format="verbose_json",
                timestamp_granularities=["segment"],
                language="ko",
                prompt=initial_prompt
            )
    finally:
        os.remove(chunk_path)

    segments = []
    for seg in result.segments:
        text = seg.text.strip()
        if not text:
            continue
        segments.append({
            "start": seg.start + offset,
            "end": seg.end + offset,
            "text": text
        })
    return segments


def extract_subtitles(video_path: str, prompt_mode: str = "off", category: str = None, custom_keywords: list = None) -> list:

    # 오디오만 먼저 추출 (속도 향상)
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        audio_path = tmp.name

    (
        ffmpeg
        .input(video_path)
        .output(audio_path, ac=1, ar=16000, format="mp3", audio_bitrate="64k")
        .overwrite_output()
        .run(quiet=True)
    )

    # initial_prompt 설정
    initial_prompt = None
    if prompt_mode == "category" and category:
        category_keywords = {
            "tech": "AI, 에이전트, LangChain, 프롬프트, 개발, 코드",
            "food": "요리, 레시피, 재료, 맛, 식당",
            "fitness": "운동, 헬스, 다이어트, 근육, 루틴"
        }
        initial_prompt = category_keywords.get(category)
    elif prompt_mode == "custom" and custom_keywords:
        keywords = list(dict.fromkeys(custom_keywords))[:20]
        keywords = [k[:30] for k in keywords]
        initial_prompt = ", ".join(keywords)

    # 전체 길이를 구해서 2분 단위 조각으로 나눔
    total_duration = float(ffmpeg.probe(audio_path)["format"]["duration"])
    offsets = [o for o in range(0, int(total_duration) + 1, CHUNK_SECONDS)]

    # 조각별로 병렬 전사 후 시간 순으로 합치기
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(_transcribe_chunk, audio_path, offset, CHUNK_SECONDS, initial_prompt)
            for offset in offsets
        ]
        segments = []
        for future in futures:
            segments.extend(future.result())

    os.remove(audio_path)

    segments.sort(key=lambda s: s["start"])

    # 디버그: Whisper가 만든 자막 원문 확인용
    print(f"\n[Whisper 디버그] 세그먼트 {len(segments)}개 (조각 {len(offsets)}개로 나눠 전사)")
    for i, s in enumerate(segments):
        duration = s["end"] - s["start"]
        flag = " ⚠️ 비정상적으로 긴 구간" if duration > 30 else ""
        print(f"  {i+1:3d}. {s['start']:7.2f}s ~ {s['end']:7.2f}s ({duration:5.1f}초){flag} | {s['text']}")
    print()

    return segments
