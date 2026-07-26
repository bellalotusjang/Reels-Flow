import ffmpeg
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()

MUSIC_DB = {
    "chill": "music/chil/alexgrohl-no-copyright-music-bounce-on-it-184234.mp3",
    "lofi": "music/lofi/loksii-no-copyright-music-211881.mp3",
    "energetic": "music/energetic/jonasblakewood-dirty-tackle-335334.mp3",
}

def analyze_mood(segments: list) -> str:
    transcript = " ".join([s["text"] for s in segments])

    response = client.chat.completions.create(
        model = "gpt-4o-mini",
        messages = [
            {
                "role": "system",
                "content": """영상 자막을 보고 어울리는 BGM 분위기를 아래 중 하나로만 답해줘.

각 분위기의 기준:
- energetic: 텐션 높은 대화, 웃음, 리액션 많음, 먹방/여행/활동적인 내용
- chill: 잔잔한 일상 대화, 편안한 톤, 감성적인 내용
- lofi: 공부/작업/집중 관련 내용, 조용하고 차분한 나레이션 위주

주의: 말이 많고 활기차면 내용이 일상이어도 energetic이야.

반드시 영어 소문자 한 단어만 답해줘: energetic, chill, lofi"""
            },
            {
                "role": "user",
                "content": transcript
            }
        ]
    )

    raw_answer = (response.choices[0].message.content or "").strip().lower()
    mood = raw_answer
    if mood not in MUSIC_DB:
        print(f"분위기 분류 실패 (원본 응답: '{raw_answer}') → 기본값 chill 사용")
        mood = "chill"  # 기본값

    print(f"감지된 분위기 {mood}")
    return mood

def add_music(
    video_path: str,
    segments: list,
    output_path: str = "output/final.mp4",
    music_mode: str = "auto",
    manual_mood: str | None = None,
) -> str:
    # 분위기 분석 (auto) 또는 사용자 수동 지정 (manual)
    if music_mode == "manual":
        selected = (manual_mood or "").strip().lower()
        if selected in MUSIC_DB:
            mood = selected
            print(f"수동 분위기 선택: {mood}")
        else:
            print(f"수동 분위기 값이 유효하지 않아 auto로 전환: {manual_mood}")
            mood = analyze_mood(segments)
    else:
        mood = analyze_mood(segments)

    music_path = MUSIC_DB[mood]
    print(f"선택된 BGM: {music_path}")

    if not os.path.exists(music_path):
        print(f"음악 파일 없음: {music_path}, 음악 없이 진행")
        return video_path

    video = ffmpeg.input(video_path)
    music = ffmpeg.input(music_path)

    # 오디오만 섞는 작업이므로 비디오는 재인코딩 없이 복사
    (
        ffmpeg
        .output(
            video.video,
            ffmpeg.filter([video.audio, music.audio], "amix", inputs=2, weights="1.0 0.15"),
            output_path,
            vcodec="copy",
            acodec="aac",
            shortest=None
        )
        .overwrite_output()
        .run(quiet=True)
    )

    print(f"음악 삽입 완료 -> {output_path}")
    return output_path