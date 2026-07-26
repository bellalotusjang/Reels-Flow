import streamlit as st
import os
import tempfile

from services.whisper_service import extract_subtitles
from services.highlight_service import extract_highlights
from services.edit_service import edit_video
from services.music_service import add_music
from services.subtitle_service import remap_subtitles, generate_srt, burn_subtitles

st.set_page_config(page_title="ReelsFlow", page_icon="🎬")
st.title("🎬 ReelsFlow")
st.caption("원본 영상을 넣으면 AI가 자동으로 릴스를 만들어드립니다.")

uploaded_file = st.file_uploader("영상을 업로드해주세요.", type=["mp4", "mov", "avi", "mkv", "webm"])

with st.expander("고급 설정"):
    prompt_mode = st.selectbox(
        "Whisper 힌트 모드",
        options=["off", "category", "custom"],
        format_func=lambda x: {"off": "끄기", "category": "카테고리", "custom": "직접 입력"}[x],
    )
    prompt_category = None
    custom_keywords = []
    if prompt_mode == "category":
        prompt_category = st.selectbox(
            "카테고리",
            options=["tech", "food", "fitness"],
            format_func=lambda x: {"tech": "기술/IT", "food": "음식", "fitness": "운동"}[x],
        )
    elif prompt_mode == "custom":
        keywords_text = st.text_input("키워드 (쉼표로 구분)", placeholder="예: AI, 판교, 프롬프트")
        custom_keywords = [k.strip() for k in keywords_text.split(",") if k.strip()]

    music_mode = st.selectbox(
        "BGM 선택",
        options=["auto", "manual"],
        format_func=lambda x: {"auto": "자동", "manual": "직접 선택"}[x],
    )
    manual_mood = None
    if music_mode == "manual":
        manual_mood = st.selectbox(
            "분위기",
            options=["energetic", "chill", "lofi"],
            format_func=lambda x: {"energetic": "활기찬", "chill": "잔잔한", "lofi": "로파이"}[x],
        )

if uploaded_file is not None:
    st.video(uploaded_file)

    if st.button("릴스 만들기", type="primary"):
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=os.path.splitext(uploaded_file.name)[1]
        ) as temp:
            temp.write(uploaded_file.read())
            video_path = temp.name

        with st.status("처리 중..", expanded=True) as status:
            st.write("자막 추출 중...")
            segments = extract_subtitles(
                video_path,
                prompt_mode=prompt_mode,
                category=prompt_category,
                custom_keywords=custom_keywords,
            )

            st.write("2️⃣ 하이라이트 분석 중...")
            highlights = extract_highlights(segments)
            if not highlights:
                status.update(
                    label="하이라이트 0개로 중단",
                    state="error",
                )
                st.warning("하이라이트를 찾지 못했습니다. 다른 영상으로 시도해 주세요.")
                st.stop()

            st.write("3️⃣ 영상 편집 중...")
            edited = edit_video(video_path, highlights)

            st.write("4️⃣ 음악 삽입 중...")
            with_music = add_music(
                edited,
                segments,
                music_mode=music_mode,
                manual_mood=manual_mood,
            )

            st.write("5️⃣ 자막 삽입 중...")
            remapped = remap_subtitles(segments, highlights)
            srt_path = generate_srt(remapped)
            final = burn_subtitles(with_music, srt_path)

            status.update(label="완료!", state="complete")

        st.success("릴스가 완성됐어요!")
        st.video(final)

        with open(final, "rb") as f:
            st.download_button(
                "📥 다운로드",
                f,
                file_name="reels_result.mp4",
                mime="video/mp4"
            )
