import ffmpeg
import os

def edit_video(video_path: str, highlights: list, output_path: str = "output/result.mp4"):
    os.makedirs("output", exist_ok=True)
    if not highlights:
        raise ValueError("highlights가 비어 있어 편집할 구간이 없습니다.")

    clip_paths = []

    #1. 각 구간 잘라내기
    for i, h in enumerate(highlights):
        clip_path = f"output/clip_{i}.mp4"
        (
            ffmpeg
            .input(video_path, ss=h["start"], to=h["end"])
            .output(
                clip_path,
                vf="crop=ih*9/16:ih:(iw-ih*9/16)/2:0,scale=1080:1920",
                vcodec="libx264",
                acodec="aac",
                preset="veryfast",
            )
            .overwrite_output()
            .run(quiet=True)
        )
        clip_paths.append(clip_path)
        print(f"클립 {i+1} 완료: {h['start']}s ~ {h['end']}s")

    # 2. 클립 이어붙이기

    list_path = "output/clips.txt"
    with open(list_path, "w") as f:
        for path in clip_paths:
            f.write(f"file '{os.path.abspath(path)}'\n")

    # 3. 클립 이어붙이기

    # 클립들이 이미 같은 코덱/해상도로 인코딩돼 있으므로 재인코딩 없이 복사
    (
        ffmpeg
        .input(list_path, format="concat", safe=0)
        .output(output_path, c="copy")
        .overwrite_output()
        .run(quiet=True)
    )

    # 4. 임시 클립 삭제
    for path in clip_paths:
        os.remove(path)
    os.remove(list_path)

    print(f"편집 완료 -> {output_path}")
    return output_path

