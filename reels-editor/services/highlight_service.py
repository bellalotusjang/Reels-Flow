from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

client = OpenAI()


def extract_highlights(segments: list, max_duration: int = 60) -> list:
    # 자막을 텍스트로 변환
    transcript = "\n".join([
        f"[{seg['start']:.1f}s ~ {seg['end']:.1f}s] {seg['text']}"
        for seg in segments
    ])

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": """너는 숏폼 영상 편집 전문가야.
주어진 영상 자막에서 릴스/쇼츠에 적합한 핵심 구간을 선정해줘.

선정 기준:
- 임팩트 있는 발언이나 핵심 메시지
- 시청자가 끝까지 볼 만한 흥미로운 내용
- 총 길이가 60초를 넘지 않도록

반드시 아래 JSON 형식으로만 답해줘. 다른 말은 하지 마:
[
  {"start": 0.0, "end": 5.2, "reason": "선정 이유"},
  {"start": 10.1, "end": 18.4, "reason": "선정 이유"}
]"""
            },
            {
                "role": "user",
                "content": f"다음 자막에서 핵심 구간을 선정해줘\n\n{transcript}"
            }
        ]
    )

    import json
    content = response.choices[0].message.content.strip()
    highlights = json.loads(content)

    return highlights
