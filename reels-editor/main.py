from services.whisper_service import extract_subtitles
from services.highlight_service import extract_highlights

# 1단계 자막 추출
print("자막 추출 중...")
segments = extract_subtitles(
    "uploads/요즘 판교사투리 1. ＂하네스 엔지니어링＂ [q1v1_btl19w].webm"
)

# 2단계 하이라이트 분석
print("하이라이트 분석중...")
highlights = extract_highlights(segments)

for h in highlights:
    print(f"[{h['start']}s ~ {h['end']}s] {h['reason']}")

    