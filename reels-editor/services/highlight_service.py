from dotenv import load_dotenv
from openai import OpenAI
import json
from concurrent.futures import ThreadPoolExecutor

load_dotenv()

client = OpenAI()

HIGHLIGHT_PROMPTS = {
    "info": "임팩트 있는 핵심 정보, 놀라운 사실 위주로",
    "vlog": "감정 표현 강한 순간, 웃긴 장면, 음식/풍경 묘사 위주로",
    "ad": "제품 장점, 후기, 혜택 강조 부분 위주로",
    "review": "장단점 핵심 요약, 추천/비추 이유 위주로",
    "education": "핵심 개념, 중요 포인트, 예시 설명 위주로",
}


def detect_video_type(segments: list) -> str:
    transcript = " ".join([s["text"] for s in segments[:20]])

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": """다음 영상 자막을 보고 영상 유형을 아래 중 하나로만 답해줘.

각 유형의 기준:
- info: 정보/지식/뉴스 전달이 목적인 영상
- vlog: 일상 기록, 여행, 먹방 등 개인의 하루나 경험을 보여주는 영상
- ad: 특정 제품/서비스의 구매를 유도하는 광고·협찬 영상 (단순히 제품이 언급되는 것만으로는 ad가 아님)
- review: 제품/콘텐츠를 써보고 장단점을 평가하는 영상
- education: 개념·기술을 가르치는 강의형 영상

주의: 브이로그에서 음식/제품/장소 얘기가 나와도 구매 유도가 목적이 아니면 vlog야.

반드시 영어 소문자 한 단어만 답해줘: info / vlog / ad / review / education""",
            },
            {"role": "user", "content": transcript},
        ],
    )

    raw_answer = (response.choices[0].message.content or "").strip().lower()
    video_type = raw_answer
    if video_type not in HIGHLIGHT_PROMPTS:
        print(f"유형 분류 실패 (원본 응답: '{raw_answer}') → 기본값 info 사용")
        video_type = "info"

    print(f"영상 유형 감지: {video_type}")
    return video_type


def snap_to_segments(clip: dict, segments: list) -> dict:
    """GPT가 만든 타임스탬프를 실제 자막 세그먼트 경계로 보정"""
    starts = [s["start"] for s in segments]
    ends = [s["end"] for s in segments]
    snapped_start = min(starts, key=lambda x: abs(x - clip["start"]))
    snapped_end = min(ends, key=lambda x: abs(x - clip["end"]))
    return {
        "start": snapped_start,
        "end": snapped_end,
        "reason": clip.get("reason", ""),
    }


def _snap_all(clips: list, segments: list) -> list:
    """스냅 후 유효하지 않거나 중복된 구간 제거"""
    snapped = []
    seen = set()
    for clip in clips:
        s = snap_to_segments(clip, segments)
        if s["end"] - s["start"] < 5:
            continue
        key = (round(s["start"], 1), round(s["end"], 1))
        if key in seen:
            continue
        seen.add(key)
        snapped.append(s)
    return snapped


def _parse_json_array(content: str) -> list:
    text = (content or "").strip()
    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()
    data = json.loads(text)
    return data if isinstance(data, list) else []


def _normalize_clips(items: list) -> list:
    normalized = []
    seen = set()
    for item in items:
        try:
            start = float(item["start"])
            end = float(item["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if end <= start:
            continue
        duration = end - start
        if duration < 5 or duration > 40:
            continue
        key = (round(start, 1), round(end, 1))
        if key in seen:
            continue
        seen.add(key)
        normalized.append(
            {
                "start": start,
                "end": end,
                "reason": item.get("reason", ""),
            }
        )
    return normalized


def extract_highlights(segments: list) -> list:
    # 영상 유형 먼저 감지
    video_type = detect_video_type(segments)
    style_prompt = HIGHLIGHT_PROMPTS[video_type]
    print(f"적용 프롬프트: {style_prompt}")

    total_duration = segments[-1]["end"]

    # 1단계: 영상을 3등분해서 구간별 후보 뽑기
    section_size = total_duration / 3
    sections = [
        [s for s in segments if s["start"] < section_size],
        [s for s in segments if section_size <= s["start"] < section_size * 2],
        [s for s in segments if s["start"] >= section_size * 2]
    ]

    def extract_section_candidates(section: list) -> list:
        transcript = "\n".join([
            f"[{seg['start']:.1f}s ~ {seg['end']:.1f}s] {seg['text']}"
            for seg in section
        ])

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": f"""너는 숏폼 영상 편집 전문가야.
주어진 자막에서 릴스 후보가 될 만한 구간을 최대 3개까지 뽑아줘.

기준: {style_prompt}

중요:
- 반드시 자막에 실제로 존재하는 타임스탬프 안에서만 선정해줘
- 임의로 숫자 만들지 마
- 각 구간은 5초 이상
- 마땅한 구간 없어도 그나마 나은 구간 뽑아줘 (빈 리스트 반환 금지)

반드시 아래 JSON 형식으로만 답해줘:
[
  {{"start": 0.0, "end": 15.0, "reason": "선정 이유"}}
]"""
                },
                {
                    "role": "user",
                    "content": f"다음 자막에서 후보 구간을 뽑아줘:\n\n{transcript}"
                }
            ]
        )

        return _parse_json_array(response.choices[0].message.content)

    # 3개 구간을 병렬로 동시에 호출 (순차 대비 약 3배 빠름)
    candidates = []
    non_empty_sections = [s for s in sections if s]
    with ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(extract_section_candidates, non_empty_sections))
    for i, section_candidates in enumerate(results):
        candidates.extend(section_candidates)
        print(f"{i+1}구간 후보 {len(section_candidates)}개 추출")

    print(f"normalize 전 후보: {len(candidates)}개")
    print("normalize 전 후보 목록:")
    for c in candidates:
        try:
            duration = float(c["end"]) - float(c["start"])
            print(f"  {c['start']}s ~ {c['end']}s ({duration:.1f}초)")
        except:
            print(f"  파싱 오류: {c}")
    candidates = _normalize_clips(candidates)
    # 하네스: GPT가 만든 타임스탬프를 실제 자막 경계로 스냅
    candidates = _snap_all(candidates, segments)
    print(f"normalize + snap 후 후보: {len(candidates)}개")
    for c in candidates:
        print(f"  {c['start']:.1f}s ~ {c['end']:.1f}s ({c['end'] - c['start']:.1f}초)")
    if not candidates:
        return []

    # 2단계: 후보 전체를 GPT에 넘겨 최종 픽
    candidates_text = "\n".join([
        f"[{c['start']:.1f}s ~ {c['end']:.1f}s] ({c['end'] - c['start']:.1f}s) {c['reason']}"
        for c in candidates
    ])

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": """너는 숏폼 영상 편집 전문가야.
아래는 영상에서 뽑은 후보 구간들이야.
이 중에서 릴스/쇼츠로 만들기 가장 좋은 구간을 골라줘.

조건:
- 총 합산 길이 50초 이상 60초 이하 (가급적 55~60초)
- 반드시 임팩트 있는 구간 위주로 선택
- 영상의 앞/중/뒤 중 정말 좋은 것만 골라줘. 억지로 균등하게 뽑지 말 것

반드시 아래 JSON 형식으로만 답해줘:
[
  {"start": 0.0, "end": 15.0, "reason": "선정 이유"}
]"""
            },
            {
                "role": "user",
                "content": f"다음 후보들 중 최종 구간을 선정해줘:\n\n{candidates_text}"
            }
        ]
    )

    content = response.choices[0].message.content
    highlights = _normalize_clips(_parse_json_array(content))
    # 하네스: 최종 픽도 실제 자막 경계로 스냅
    highlights = _snap_all(highlights, segments)

    selected_keys = {(round(h["start"], 1), round(h["end"], 1)) for h in highlights}
    total_duration = sum(h["end"] - h["start"] for h in highlights)

    # 모델이 짧게 뽑았을 때 후보를 자동 보충해서 최소 50초 맞추기
    remaining = sorted(
        [
            c
            for c in candidates
            if (round(c["start"], 1), round(c["end"], 1)) not in selected_keys
        ],
        key=lambda x: x["end"] - x["start"],
        reverse=True,
    )

    for clip in remaining:
        if total_duration >= 50:
            break
        clip_duration = clip["end"] - clip["start"]
        if total_duration + clip_duration > 60:
            continue
        highlights.append(clip)
        total_duration += clip_duration
        selected_keys.add((round(clip["start"], 1), round(clip["end"], 1)))

    while total_duration > 60 and highlights:
        removed = highlights.pop()
        total_duration -= removed["end"] - removed["start"]

    # 시간순 정렬 (편집 순서가 뒤죽박죽 되는 것 방지)
    highlights.sort(key=lambda h: h["start"])

    print(f"최종 선정: {len(highlights)}개 / 총 {total_duration:.1f}초")
    for h in highlights:
        print(f"  {h['start']:.1f}s ~ {h['end']:.1f}s ({h['end'] - h['start']:.1f}초)")

    return highlights
