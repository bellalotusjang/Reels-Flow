import time

from services.whisper_service import extract_subtitles
from services.highlight_service import extract_highlights
from services.edit_service import edit_video
from services.music_service import add_music
from services.subtitle_service import remap_subtitles, generate_srt, burn_subtitles

# 입력/옵션 설정
VIDEO_PATH = "uploads/요즘 판교사투리 1. ＂하네스 엔지니어링＂ [q1v1_btl19w].webm"

# Whisper 힌트 모드: off | category | custom
PROMPT_MODE = "off"
PROMPT_CATEGORY = None  # 예: "tech", "food", "fitness"
CUSTOM_KEYWORDS = []  # 예: ["운동", "루틴", "단백질"]

# BGM 선택 모드: auto | manual
MUSIC_MODE = "auto"
MANUAL_MOOD = None  # manual 모드일 때: "energetic" | "chill" | "lofi"

video_path = VIDEO_PATH

start = time.time()

print("자막 추출 중...")
segments = extract_subtitles(
    video_path,
    prompt_mode=PROMPT_MODE,
    category=PROMPT_CATEGORY,
    custom_keywords=CUSTOM_KEYWORDS,
)
print(f"✅ 자막 추출: {time.time() - start:.1f}초")
t = time.time()

print("하이라이트 분석 중...")
highlights = extract_highlights(segments)
if not highlights:
    print("하이라이트가 0개라서 편집을 중단합니다.")
    raise SystemExit(0)
print(f"✅ 하이라이트 분석: {time.time() - t:.1f}초")
t = time.time()

print("영상 편집 중...")
edited = edit_video(video_path, highlights)
print(f"✅ 영상 편집: {time.time() - t:.1f}초")
t = time.time()

print("음악 삽입 중...")
with_music = add_music(edited, segments, music_mode=MUSIC_MODE, manual_mood=MANUAL_MOOD)
print(f"✅ 음악 삽입: {time.time() - t:.1f}초")
t = time.time()

print("자막 삽입 중...")
remapped = remap_subtitles(segments, highlights)
srt_path = generate_srt(remapped)
final = burn_subtitles(with_music, srt_path)
print(f"✅ 자막 삽입: {time.time() - t:.1f}초")

print(f"🎬 총 소요시간: {time.time() - start:.1f}초")
