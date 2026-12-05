"""English and Simplified Chinese UI text, keyed by the Korean source text.

Add an entry to BOTH catalogs whenever a new ``tr("...")`` text is added;
``tests/test_i18n.py`` fails otherwise. Keep ``{placeholders}`` identical.
"""

from __future__ import annotations

EN: dict[str, str] = {
    # ---- about / help
    "이 프로그램은 다음 오픈 소스 소프트웨어를 사용합니다. "
    "각 구성 요소에는 해당 라이선스가 적용됩니다.": "This program uses the following open-source "
    "software. Each component is covered by its own license.",
    "표시": "shown",
    "없음 (워터마크 제거 빌드)": "none (watermark-free build)",
    "사용 방법": "User Guide",
    "닫기": "Close",
    "쇼츠 비디오 메이커": "Shorts Video Maker",
    "버전": "Version",
    "가로로 찍은 춤 영상에서 댄서마다 세로 쇼츠(9:16) 영상을 자동으로 만듭니다.": "Automatically "
    "turns a horizontal dance video into a vertical short (9:16) for each dancer.",
    "개발자": "Developer",
    "이메일": "Email",
    "라이선스": "License",
    "상업적 목적이 아니라면 누구나 무료로 사용할 수 있습니다.": "Free for anyone to use for "
    "non-commercial purposes.",
    "상업적으로 이용하려면 개발자에게 이메일로 문의해 주세요.": "For commercial use, please "
    "contact the developer by email.",
    "워터마크": "Watermark",
    "쇼츠 비디오 메이커 정보": "About Shorts Video Maker",
    "확인": "OK",
    # ---- stages / results
    "모델 준비 중": "Preparing the model",
    "① 분석 중 (사람 검출·추적)": "① Analysing (detecting and tracking people)",
    "댄서 선별 중": "Selecting dancers",
    "② 쇼츠 영상 만드는 중": "② Making the shorts",
    "레거시 방식으로 처리 중": "Processing (legacy mode)",
    "댄서 {id}": "Dancer {id}",
    "인물 {id}": "Person {id}",
    "그룹샷": "Group shot",
    "디버그": "Debug",
    # ---- main window
    "모든 파일": "All files",
    "영상 파일을 선택하거나 창에 끌어다 놓으세요": "Choose a video file or drag it onto the window",
    "찾아보기…": "Browse…",
    "결과를 저장할 폴더": "Folder where results are saved",
    "파일": "Files",
    "기본값으로 되돌리기": "Restore defaults",
    "아래 처리 옵션을 모두 처음 상태로 되돌립니다.": "Resets all processing options below "
    "to their initial values.",
    "전체 선택": "Select all",
    "전체 해제": "Select none",
    "선별 다시 적용": "Re-apply selection",
    "분석을 반복하지 않고 '댄서 선별' 설정만 다시 적용합니다.": "Re-applies only the "
    "'Dancer selection' settings without analysing again.",
    "미리보기 크게 보기": "Open preview image",
    "댄서": "Dancers",
    "① 분석 · 댄서 찾기": "① Analyse · find dancers",
    "영상 전체에서 사람을 검출·추적하고 댄서를 골라 미리보기를 보여 줍니다. "
    "결과를 확인한 뒤 원하는 댄서만 골라 영상을 만들 수 있습니다.": "Detects and tracks people "
    "through the whole video, picks the dancers and shows a preview. You can then choose "
    "which dancers to make videos for.",
    "② 쇼츠 만들기": "② Make shorts",
    "분석하지 않았다면 분석부터 자동으로 진행합니다.": "If the video has not been analysed yet, "
    "the analysis runs first automatically.",
    "취소": "Cancel",
    "대기 중": "Ready",
    "파일 열기": "Open file",
    "출력 폴더 열기": "Open output folder",
    "결과": "Results",
    "로그": "Log",
    "파일(&F)": "&File",
    "영상 열기…": "Open video…",
    "종료": "Quit",
    "설정(&S)": "&Settings",
    "환경설정…": "Preferences…",
    "언어 (Language · 语言)": "Language (언어 · 语言)",
    "처리 옵션 기본값으로 되돌리기": "Restore default processing options",
    "모델 폴더 열기": "Open model folder",
    "도움말(&H)": "&Help",
    "로그·데이터 폴더 열기": "Open log/data folder",
    "입력 영상 선택": "Choose input video",
    "출력 폴더 선택": "Choose output folder",
    "시작하는 중…": "Starting…",
    "분석 완료 — 만들 댄서를 확인하세요": "Analysis finished — check the dancers to make",
    "오류가 발생했습니다": "An error occurred",
    "오류": "Error",
    "처리 중 오류가 발생했습니다.\n\n{message}": "An error occurred while processing.\n\n{message}",
    "취소되었습니다 (미완성 파일은 삭제됨)": "Cancelled (unfinished files were deleted)",
    "동영상": "Videos",
    "입력 영상": "Input video",
    "출력 폴더": "Output folder",
    "영상을 선택하면 미리보기가 표시됩니다": "A preview appears when you choose a video",
    "⚠ ffmpeg를 찾지 못했습니다 — 결과에 오디오가 들어가지 않습니다. "
    "(pip install imageio-ffmpeg 또는 ffmpeg 설치)": "⚠ ffmpeg was not found — results will "
    "have no audio. (pip install imageio-ffmpeg, or install ffmpeg)",
    "작업 중에는 다른 영상을 열 수 없습니다": "Another video cannot be opened while a job "
    "is running",
    "⚠ 파일을 찾을 수 없습니다": "⚠ File not found",
    "무대 영역": "Stage area",
    "먼저 입력 영상을 선택하세요.": "Choose an input video first.",
    "댄서 {id}    {start:6.1f}초 – {end:6.1f}초    "
    "등장 {coverage:.0%}    전신 {full_body:.0%}": "Dancer {id}    {start:6.1f}s – "
    "{end:6.1f}s    on screen {coverage:.0%}    full body {full_body:.0%}",
    "레거시 모드에서는 댄서 선별을 사용하지 않습니다. '② 쇼츠 만들기'를 누르세요.": "Legacy "
    "mode does not use dancer selection. Click '② Make shorts'.",
    "취소하는 중… (진행 중인 프레임을 마무리합니다)": "Cancelling… (finishing the current frame)",
    "완료 — 영상 {count}개를 만들었습니다": "Done — {count} video(s) created",
    "완료 — 만들어진 영상이 없습니다 (로그를 확인하세요)": "Done — no video was created "
    "(see the log)",
    "작업이 진행 중입니다. 취소하고 종료할까요?": "A job is running. Cancel it and quit?",
    "⚠ 영상을 열 수 없습니다: {error}": "⚠ Cannot open the video: {error}",
    "'① 분석 · 댄서 찾기'를 누르면 영상 속 댄서를 찾아 여기에 보여 줍니다. "
    "바로 '② 쇼츠 만들기'를 눌러도 됩니다(모든 댄서 출력).": "Click '① Analyse · find "
    "dancers' to find the dancers in the video and list them here. You can also click "
    "'② Make shorts' right away (makes every dancer).",
    "입력 영상을 찾을 수 없습니다: {path}": "Input video not found: {path}",
    "설정 확인": "Check settings",
    "댄서 선택": "Choose dancers",
    "만들 댄서를 한 명 이상 체크하세요.": "Tick at least one dancer to make.",
    "남은 시간 약 {time}": "About {time} left",
    "⚠ 댄서를 찾지 못했습니다. '댄서 선별' 탭에서 댄서 수를 직접 지정하거나 "
    "최소 등장 비율을 낮춘 뒤 '선별 다시 적용'을 눌러 보세요.": "⚠ No dancers were found. "
    "On the 'Dancer selection' tab, set the number of dancers or lower the minimum screen "
    "time, then click 'Re-apply selection'.",
    "⚠ 선별 설정이 바뀌었습니다. '선별 다시 적용'을 누르세요 "
    "(쇼츠 만들기를 누르면 자동으로 다시 적용 후 모든 댄서를 만듭니다).": "⚠ The selection "
    "settings changed. Click 'Re-apply selection' ('Make shorts' re-applies them "
    "automatically and makes every dancer).",
    "댄서 {n}명을 찾았습니다 (번호는 왼쪽부터). 만들 댄서를 체크하세요 — "
    "{k}명 선택됨. 회색 박스는 제외된 사람(관객 등)입니다.": "Found {n} dancer(s), numbered "
    "from the left. Tick the dancers to make — {k} selected. Grey boxes are people that "
    "were left out (audience etc.).",
    # ---- options form
    "출력 · 카메라": "Output · Camera",
    "댄서 선별": "Dancer selection",
    "분석": "Analysis",
    "레거시 모드": "Legacy mode",
    "직접 입력": "Custom",
    "출력 해상도": "Output resolution",
    "따라가기 (몸 크기에 맞춤)": "Follow (fit to body size)",
    "다이내믹 줌 (동작 크기에 따라 줌인/아웃)": "Dynamic zoom (zooms with the movement)",
    "사람의 키와 폭에 여백 비율을 곱한 크기로 화면을 잡습니다. (--disable-zoom)": "Frames the "
    "person's height and width multiplied by the margin ratio. (--disable-zoom)",
    "사람의 몸 폭 × 줌 배율로 화면 폭을 정합니다. 팔을 펼치면 줌아웃, "
    "모으면 줌인됩니다. (--enable-zoom)": "Frame width = body width × zoom factor. Spreading "
    "the arms zooms out, bringing them in zooms in. (--enable-zoom)",
    "카메라 모드": "Camera mode",
    "따라가기 모드에서 사람 크기 대비 화면 크기. 1.0은 여백 없음, "
    "클수록 여백이 많아집니다. (--padding-ratio)": "Follow mode: frame size relative to the "
    "person. 1.0 means no margin; larger values add more space. (--padding-ratio)",
    "여백 비율": "Margin ratio",
    "다이내믹 줌 모드에서 몸 폭 대비 화면 폭 배율. (--zoom-factor)": "Dynamic zoom: frame "
    "width as a multiple of the body width. (--zoom-factor)",
    "줌 배율": "Zoom factor",
    "카메라 이동(패닝)을 얼마나 부드럽게 할지. 클수록 차분합니다. (--smoothing)": "How smooth "
    "the camera movement (panning) is. Larger is calmer. (--smoothing)",
    "이동 부드러움": "Pan smoothing",
    "줌 변화를 얼마나 부드럽게 할지. (--zoom-smoothing)": "How smooth zoom changes are. "
    "(--zoom-smoothing)",
    "줌 부드러움": "Zoom smoothing",
    "댄서 전체를 함께 담은 세로 영상을 추가로 만듭니다. (--group-shot)": "Also makes a vertical "
    "video that shows all dancers together. (--group-shot)",
    "각 댄서가 보이는 구간만이 아니라 원본 전체 길이로 출력합니다. "
    "여러 영상을 나란히 편집할 때 싱크가 맞습니다. (--full-length)": "Outputs the full length "
    "of the original, not only the part where each dancer is visible, so several videos "
    "stay in sync when edited side by side. (--full-length)",
    "원본 영상의 음악을 결과 영상에 넣습니다. (해제 시 --no-audio)": "Puts the music of the "
    "original video into the results. (unticked: --no-audio)",
    "모든 검출 결과와 각 댄서의 카메라 영역을 표시한 확인용 영상을 만듭니다. "
    "(--debug-video)": "Makes a check video showing every detection and each dancer's camera "
    "frame. (--debug-video)",
    "H.264 화질. 낮을수록 고화질·대용량입니다. 18 ≈ 원본과 구분 어려움, "
    "23 = 일반 화질. (--crf)": "H.264 quality. Lower means better quality and bigger files. "
    "18 ≈ hard to tell from the original, 23 = normal quality. (--crf)",
    "화질 (CRF)": "Quality (CRF)",
    "인코딩 속도. 느릴수록 같은 화질에서 파일이 작아집니다. (--preset)": "Encoding speed. "
    "Slower gives smaller files at the same quality. (--preset)",
    "인코딩 속도": "Encoding speed",
    "자동 감지": "Automatic",
    "영상 전체를 보고 댄서 수를 자동으로 판단합니다.": "Decides the number of dancers from "
    "the whole video.",
    "점수가 높은 순으로 이 인원만 댄서로 출력합니다. (--num-dancers)": "Outputs only this many "
    "dancers, highest score first. (--num-dancers)",
    "댄서 수": "Number of dancers",
    "영상 길이 중 이 비율 이상 등장해야 댄서로 인정합니다. 잠깐 지나가는 "
    "스태프 등을 걸러냅니다. 자동 감지일 때만 적용됩니다. (--min-coverage)": "A person must "
    "be on screen for at least this share of the video to count as a dancer. Filters out "
    "staff passing by. Used only in automatic mode. (--min-coverage)",
    "최소 등장 비율": "Minimum screen time",
    "영역 지정…": "Select area…",
    "해제": "Clear",
    "관객은 화면 아래쪽에 잘려 보이는 특징으로 자동 제외됩니다. 그래도 관객이 "
    "섞이면 <b>무대 영역</b>을 지정하거나 <b>댄서 수</b>를 직접 정해 주세요.<br>"
    "선별 설정은 분석을 다시 하지 않고 즉시 다시 적용할 수 있습니다.": "Audience members are "
    "left out automatically because they appear cut off at the bottom of the picture. If "
    "some still get in, set the <b>stage area</b> or the <b>number of dancers</b>.<br>"
    "Selection settings can be re-applied instantly without analysing again.",
    "사람 검출용 YOLO 포즈 모델. n(빠름) < s < m(정확). 처음 사용 시 자동으로 "
    "내려받습니다. (--model)": "YOLO pose model used to detect people. n (fast) < s < m "
    "(accurate). Downloaded automatically on first use. (--model)",
    "파일…": "File…",
    "검출 모델": "Detection model",
    "검출 해상도. 4K처럼 사람이 작게 나오는 영상은 1280 이상을 권장합니다. "
    "(--imgsz)": "Detection resolution. For videos where people look small, such as 4K, "
    "1280 or more is recommended. (--imgsz)",
    "분석 해상도": "Analysis resolution",
    "N 프레임마다 한 번만 분석해 속도를 높입니다. 사이 프레임은 보간됩니다. "
    "(--analysis-stride)": "Analyses only every Nth frame to go faster; frames in between "
    "are interpolated. (--analysis-stride)",
    "분석 간격": "Analysis interval",
    "출력 폴더의 .cache에 분석 결과를 저장해 두고, 같은 영상은 다시 분석하지 "
    "않습니다. (해제 시 --no-cache)": "Saves the analysis in .cache inside the output folder "
    "so the same video is not analysed twice. (unticked: --no-cache)",
    "저장된 분석 결과가 있어도 처음부터 다시 검출합니다. (--reanalyze)": "Detects again from "
    "scratch even if a saved analysis exists. (--reanalyze)",
    "레거시(단일 패스) 방식 사용": "Use the legacy (single-pass) method",
    "이전 버전의 처리 방식입니다. 한 명이 나오는 영상 비교용으로 남겨 두었습니다. "
    "(--legacy)": "The processing method of earlier versions, kept for comparison on "
    "single-person videos. (--legacy)",
    "여러 명·관객이 있는 영상에는 기본(멀티 댄서) 방식을 권장합니다. "
    "레거시 방식은 오디오를 넣지 않습니다.": "For videos with several people or an audience, "
    "the default (multi-dancer) method is recommended. The legacy method adds no audio.",
    "레거시 설정": "Legacy settings",
    "특정 ID만": "Only this ID",
    "이 ID의 사람만 처리합니다. (--person-id)": "Processes only the person with this ID. "
    "(--person-id)",
    "인물 ID": "Person ID",
    "검출 신뢰도 하한 (--confidence)": "Minimum detection confidence (--confidence)",
    "검출 신뢰도": "Detection confidence",
    "동시에 추적할 최대 인원 (--max-persons)": "Maximum number of people tracked at once "
    "(--max-persons)",
    "최대 인원": "Maximum people",
    "겹친 검출을 하나로 볼 IoU 기준 (--iou-threshold)": "IoU above which overlapping "
    "detections are merged (--iou-threshold)",
    "겹침 기준 (IoU)": "Overlap threshold (IoU)",
    "N 프레임씩 건너뛰며 처리 (0 = 전부) (--frame-skip)": "Skip N frames between processed "
    "frames (0 = none) (--frame-skip)",
    "프레임 건너뛰기": "Frame skip",
    "전신 판단 기준: 화면 높이 대비 사람 키 비율 (--min-body-height-ratio)": "Full-body test: "
    "person height relative to the frame height (--min-body-height-ratio)",
    "최소 키 비율": "Minimum height ratio",
    "사람이 안 보여도 추적을 유지할 프레임 수 (--active-track-window)": "Frames a track is kept "
    "while the person is not visible (--active-track-window)",
    "추적 유지": "Track hold",
    "이 이상 놓치면 추적을 종료 (--max-missed-frames)": "End a track after missing it for "
    "this many frames (--max-missed-frames)",
    "최대 미검출": "Maximum missed frames",
    "추적 매칭 비용 기준. 클수록 느슨하게 매칭 (--cost-threshold)": "Track matching cost "
    "limit. Larger matches more loosely (--cost-threshold)",
    "매칭 비용 기준": "Matching cost limit",
    "레거시 방식용 YOLO 검출 모델 (--legacy-model)": "YOLO detection model for the legacy "
    "method (--legacy-model)",
    "YOLO 포즈 모델 선택": "Choose a YOLO pose model",
    "PyTorch 모델 (*.pt)": "PyTorch models (*.pt)",
    "그룹샷도 만들기 (모든 댄서를 한 화면에)": "Also make a group shot (all dancers together)",
    "모든 영상을 원본 전체 길이로 (편집용 동기화)": "Full original length for every video "
    "(for synced editing)",
    "원본 오디오 포함": "Include the original audio",
    "디버그 영상 만들기 (검출 결과·카메라 영역 표시)": "Make a debug video (shows detections "
    "and camera frames)",
    "분석 결과 캐시 사용": "Use the analysis cache",
    "캐시를 무시하고 다시 분석": "Ignore the cache and analyse again",
    "전신이 보이는 사람만 추적": "Track only people whose full body is visible",
    "전체 화면": "Whole picture",
    " 초": " s",
    " 명": "",
    " 프레임마다": " frame step",
    " 프레임": " frames",
    # ---- preferences
    "환경설정": "Preferences",
    "시작할 때 마지막으로 작업한 영상 다시 열기": "Reopen the last video at startup",
    "일반": "General",
    "언어를 바꾸면 창이 바로 새 언어로 다시 표시됩니다.": "When you change the language, the "
    "window is shown again in the new language right away.",
    "영상이 있는 폴더 안의 '{folder}' 폴더": "A '{folder}' folder next to the video",
    "항상 이 폴더에 저장:": "Always save to this folder:",
    "결과를 모아 둘 폴더": "Folder for all results",
    "영상을 다 만들면 출력 폴더 열기": "Open the output folder when the videos are done",
    "작업이 끝나면 알림 (알림음, 작업 표시줄/Dock 아이콘 깜빡임)": "Notify when a job ends "
    "(sound, flashing taskbar/Dock icon)",
    "출력": "Output",
    "작업 중에는 컴퓨터가 잠자기 모드로 들어가지 않게 하기": "Keep the computer from sleeping "
    "while a job runs",
    "긴 영상을 처리하는 도중 컴퓨터가 잠들면 작업이 멈춥니다. 화면은 꺼질 수 "
    "있습니다.": "If the computer goes to sleep while processing a long video, the job "
    "stops. The screen may still turn off.",
    "작업": "Processing",
    "폴더": "Folders",
    "기본값 복원": "Restore defaults",
    "새 영상을 열 때 기본 출력 폴더:": "Default output folder for a newly opened video:",
    # ---- stage area dialog
    "무대 영역 지정": "Select the stage area",
    "마우스로 드래그해서 <b>댄서가 서 있는 무대 영역</b>을 지정하세요. "
    "발 위치(사람 박스의 아래쪽 중앙)가 이 영역 밖인 사람은 무시됩니다. "
    "관객이 많은 영상에서는 무대 바닥선 바로 아래까지만 지정하면 효과적입니다.": "Drag with "
    "the mouse to mark <b>the stage area where the dancers stand</b>. People whose feet "
    "(bottom centre of their box) are outside this area are ignored. With a large audience, "
    "it works well to end the area just below the stage floor line.",
    "하단 15% 제외": "Exclude bottom 15%",
    "영역 해제 (전체 화면)": "Clear area (whole picture)",
    "영역: 전체 화면": "Area: whole picture",
    "영역: {roi}": "Area: {roi}",
}

ZH: dict[str, str] = {
    # ---- about / help
    "이 프로그램은 다음 오픈 소스 소프트웨어를 사용합니다. "
    "각 구성 요소에는 해당 라이선스가 적용됩니다.": "本程序使用了以下开源软件，各组件适用其各自的许可证。",
    "표시": "显示",
    "없음 (워터마크 제거 빌드)": "无（无水印版本）",
    "사용 방법": "使用说明",
    "닫기": "关闭",
    "쇼츠 비디오 메이커": "短视频制作器",
    "버전": "版本",
    "가로로 찍은 춤 영상에서 댄서마다 세로 쇼츠(9:16) 영상을 자동으로 만듭니다.": "从横向拍摄的"
    "舞蹈视频中，自动为每位舞者生成竖屏短视频（9:16）。",
    "개발자": "开发者",
    "이메일": "电子邮件",
    "라이선스": "许可证",
    "상업적 목적이 아니라면 누구나 무료로 사용할 수 있습니다.": "非商业用途可免费使用。",
    "상업적으로 이용하려면 개발자에게 이메일로 문의해 주세요.": "如需商业使用，请通过电子邮件联系开发者。",
    "워터마크": "水印",
    "쇼츠 비디오 메이커 정보": "关于短视频制作器",
    "확인": "确定",
    # ---- stages / results
    "모델 준비 중": "正在准备模型",
    "① 분석 중 (사람 검출·추적)": "① 正在分析（检测并跟踪人物）",
    "댄서 선별 중": "正在筛选舞者",
    "② 쇼츠 영상 만드는 중": "② 正在生成短视频",
    "레거시 방식으로 처리 중": "正在处理（旧版模式）",
    "댄서 {id}": "舞者 {id}",
    "인물 {id}": "人物 {id}",
    "그룹샷": "合影镜头",
    "디버그": "调试",
    # ---- main window
    "모든 파일": "所有文件",
    "영상 파일을 선택하거나 창에 끌어다 놓으세요": "请选择视频文件，或将其拖到窗口中",
    "찾아보기…": "浏览…",
    "결과를 저장할 폴더": "保存结果的文件夹",
    "파일": "文件",
    "기본값으로 되돌리기": "恢复默认值",
    "아래 처리 옵션을 모두 처음 상태로 되돌립니다.": "将下方所有处理选项恢复为初始值。",
    "전체 선택": "全选",
    "전체 해제": "全不选",
    "선별 다시 적용": "重新筛选",
    "분석을 반복하지 않고 '댄서 선별' 설정만 다시 적용합니다.": "无需重新分析，只重新应用“舞者筛选”设置。",
    "미리보기 크게 보기": "查看大图预览",
    "댄서": "舞者",
    "① 분석 · 댄서 찾기": "① 分析 · 查找舞者",
    "영상 전체에서 사람을 검출·추적하고 댄서를 골라 미리보기를 보여 줍니다. "
    "결과를 확인한 뒤 원하는 댄서만 골라 영상을 만들 수 있습니다.": "在整段视频中检测并跟踪人物，"
    "选出舞者并显示预览。确认结果后，可以只为想要的舞者生成视频。",
    "② 쇼츠 만들기": "② 生成短视频",
    "분석하지 않았다면 분석부터 자동으로 진행합니다.": "如果尚未分析，会先自动进行分析。",
    "취소": "取消",
    "대기 중": "就绪",
    "파일 열기": "打开文件",
    "출력 폴더 열기": "打开输出文件夹",
    "결과": "结果",
    "로그": "日志",
    "파일(&F)": "文件(&F)",
    "영상 열기…": "打开视频…",
    "종료": "退出",
    "설정(&S)": "设置(&S)",
    "환경설정…": "偏好设置…",
    "언어 (Language · 语言)": "语言 (Language · 언어)",
    "처리 옵션 기본값으로 되돌리기": "恢复默认处理选项",
    "모델 폴더 열기": "打开模型文件夹",
    "도움말(&H)": "帮助(&H)",
    "로그·데이터 폴더 열기": "打开日志/数据文件夹",
    "입력 영상 선택": "选择输入视频",
    "출력 폴더 선택": "选择输出文件夹",
    "시작하는 중…": "正在启动…",
    "분석 완료 — 만들 댄서를 확인하세요": "分析完成 — 请确认要生成的舞者",
    "오류가 발생했습니다": "发生错误",
    "오류": "错误",
    "처리 중 오류가 발생했습니다.\n\n{message}": "处理时发生错误。\n\n{message}",
    "취소되었습니다 (미완성 파일은 삭제됨)": "已取消（未完成的文件已删除）",
    "동영상": "视频",
    "입력 영상": "输入视频",
    "출력 폴더": "输出文件夹",
    "영상을 선택하면 미리보기가 표시됩니다": "选择视频后将显示预览",
    "⚠ ffmpeg를 찾지 못했습니다 — 결과에 오디오가 들어가지 않습니다. "
    "(pip install imageio-ffmpeg 또는 ffmpeg 설치)": "⚠ 未找到 ffmpeg — 结果将没有声音。"
    "（pip install imageio-ffmpeg 或安装 ffmpeg）",
    "작업 중에는 다른 영상을 열 수 없습니다": "处理过程中无法打开其他视频",
    "⚠ 파일을 찾을 수 없습니다": "⚠ 找不到文件",
    "무대 영역": "舞台区域",
    "먼저 입력 영상을 선택하세요.": "请先选择输入视频。",
    "댄서 {id}    {start:6.1f}초 – {end:6.1f}초    "
    "등장 {coverage:.0%}    전신 {full_body:.0%}": "舞者 {id}    {start:6.1f}秒 – "
    "{end:6.1f}秒    出镜 {coverage:.0%}    全身 {full_body:.0%}",
    "레거시 모드에서는 댄서 선별을 사용하지 않습니다. '② 쇼츠 만들기'를 누르세요.": "旧版模式"
    "不使用舞者筛选。请点击“② 生成短视频”。",
    "취소하는 중… (진행 중인 프레임을 마무리합니다)": "正在取消…（正在完成当前帧）",
    "완료 — 영상 {count}개를 만들었습니다": "完成 — 已生成 {count} 个视频",
    "완료 — 만들어진 영상이 없습니다 (로그를 확인하세요)": "完成 — 没有生成视频（请查看日志）",
    "작업이 진행 중입니다. 취소하고 종료할까요?": "任务正在进行中。要取消并退出吗？",
    "⚠ 영상을 열 수 없습니다: {error}": "⚠ 无法打开视频：{error}",
    "'① 분석 · 댄서 찾기'를 누르면 영상 속 댄서를 찾아 여기에 보여 줍니다. "
    "바로 '② 쇼츠 만들기'를 눌러도 됩니다(모든 댄서 출력).": "点击“① 分析 · 查找舞者”，"
    "会找出视频中的舞者并显示在这里。也可以直接点击“② 生成短视频”（生成所有舞者）。",
    "입력 영상을 찾을 수 없습니다: {path}": "找不到输入视频：{path}",
    "설정 확인": "检查设置",
    "댄서 선택": "选择舞者",
    "만들 댄서를 한 명 이상 체크하세요.": "请至少勾选一位要生成的舞者。",
    "남은 시간 약 {time}": "剩余约 {time}",
    "⚠ 댄서를 찾지 못했습니다. '댄서 선별' 탭에서 댄서 수를 직접 지정하거나 "
    "최소 등장 비율을 낮춘 뒤 '선별 다시 적용'을 눌러 보세요.": "⚠ 未找到舞者。请在“舞者筛选”"
    "选项卡中指定舞者人数或降低最低出镜比例，然后点击“重新筛选”。",
    "⚠ 선별 설정이 바뀌었습니다. '선별 다시 적용'을 누르세요 "
    "(쇼츠 만들기를 누르면 자동으로 다시 적용 후 모든 댄서를 만듭니다).": "⚠ 筛选设置已更改。"
    "请点击“重新筛选”（点击生成短视频会自动重新筛选并生成所有舞者）。",
    "댄서 {n}명을 찾았습니다 (번호는 왼쪽부터). 만들 댄서를 체크하세요 — "
    "{k}명 선택됨. 회색 박스는 제외된 사람(관객 등)입니다.": "找到 {n} 位舞者（从左往右编号）。"
    "请勾选要生成的舞者 — 已选择 {k} 位。灰色框是被排除的人（观众等）。",
    # ---- options form
    "출력 · 카메라": "输出 · 镜头",
    "댄서 선별": "舞者筛选",
    "분석": "分析",
    "레거시 모드": "旧版模式",
    "직접 입력": "自定义",
    "출력 해상도": "输出分辨率",
    "따라가기 (몸 크기에 맞춤)": "跟随（按身体大小取景）",
    "다이내믹 줌 (동작 크기에 따라 줌인/아웃)": "动态缩放（随动作幅度推拉镜头）",
    "사람의 키와 폭에 여백 비율을 곱한 크기로 화면을 잡습니다. (--disable-zoom)": "按人物身高和"
    "宽度乘以留白比例来取景。(--disable-zoom)",
    "사람의 몸 폭 × 줌 배율로 화면 폭을 정합니다. 팔을 펼치면 줌아웃, "
    "모으면 줌인됩니다. (--enable-zoom)": "画面宽度 = 身体宽度 × 缩放倍数。张开手臂时拉远，"
    "收拢时推近。(--enable-zoom)",
    "카메라 모드": "镜头模式",
    "따라가기 모드에서 사람 크기 대비 화면 크기. 1.0은 여백 없음, "
    "클수록 여백이 많아집니다. (--padding-ratio)": "跟随模式下画面相对人物的大小。1.0 为无留白，"
    "数值越大留白越多。(--padding-ratio)",
    "여백 비율": "留白比例",
    "다이내믹 줌 모드에서 몸 폭 대비 화면 폭 배율. (--zoom-factor)": "动态缩放模式下画面宽度相对"
    "身体宽度的倍数。(--zoom-factor)",
    "줌 배율": "缩放倍数",
    "카메라 이동(패닝)을 얼마나 부드럽게 할지. 클수록 차분합니다. (--smoothing)": "镜头移动"
    "（平移）的平滑程度。数值越大越平稳。(--smoothing)",
    "이동 부드러움": "移动平滑度",
    "줌 변화를 얼마나 부드럽게 할지. (--zoom-smoothing)": "缩放变化的平滑程度。(--zoom-smoothing)",
    "줌 부드러움": "缩放平滑度",
    "댄서 전체를 함께 담은 세로 영상을 추가로 만듭니다. (--group-shot)": "另外生成一个包含所有"
    "舞者的竖屏视频。(--group-shot)",
    "각 댄서가 보이는 구간만이 아니라 원본 전체 길이로 출력합니다. "
    "여러 영상을 나란히 편집할 때 싱크가 맞습니다. (--full-length)": "按原视频的完整长度输出，"
    "而不只是舞者出现的片段。多个视频并排剪辑时可保持同步。(--full-length)",
    "원본 영상의 음악을 결과 영상에 넣습니다. (해제 시 --no-audio)": "将原视频的音乐加入结果视频。"
    "（取消勾选时为 --no-audio）",
    "모든 검출 결과와 각 댄서의 카메라 영역을 표시한 확인용 영상을 만듭니다. "
    "(--debug-video)": "生成一个标出所有检测结果和每位舞者取景范围的检查用视频。(--debug-video)",
    "H.264 화질. 낮을수록 고화질·대용량입니다. 18 ≈ 원본과 구분 어려움, "
    "23 = 일반 화질. (--crf)": "H.264 画质。数值越低画质越高、文件越大。18 ≈ 与原片几乎无差别，"
    "23 = 普通画质。(--crf)",
    "화질 (CRF)": "画质 (CRF)",
    "인코딩 속도. 느릴수록 같은 화질에서 파일이 작아집니다. (--preset)": "编码速度。越慢，"
    "同等画质下文件越小。(--preset)",
    "인코딩 속도": "编码速度",
    "자동 감지": "自动检测",
    "영상 전체를 보고 댄서 수를 자동으로 판단합니다.": "根据整段视频自动判断舞者人数。",
    "점수가 높은 순으로 이 인원만 댄서로 출력합니다. (--num-dancers)": "按得分从高到低，只输出"
    "这么多位舞者。(--num-dancers)",
    "댄서 수": "舞者人数",
    "영상 길이 중 이 비율 이상 등장해야 댄서로 인정합니다. 잠깐 지나가는 "
    "스태프 등을 걸러냅니다. 자동 감지일 때만 적용됩니다. (--min-coverage)": "出镜时间至少"
    "达到视频长度的这一比例才算舞者，可过滤短暂经过的工作人员等。仅在自动检测时生效。"
    "(--min-coverage)",
    "최소 등장 비율": "最低出镜比例",
    "영역 지정…": "指定区域…",
    "해제": "清除",
    "관객은 화면 아래쪽에 잘려 보이는 특징으로 자동 제외됩니다. 그래도 관객이 "
    "섞이면 <b>무대 영역</b>을 지정하거나 <b>댄서 수</b>를 직접 정해 주세요.<br>"
    "선별 설정은 분석을 다시 하지 않고 즉시 다시 적용할 수 있습니다.": "观众因为在画面底部只露出"
    "一部分，会被自动排除。如果仍有观众混入，请指定<b>舞台区域</b>或直接设置<b>舞者人数</b>。"
    "<br>筛选设置无需重新分析即可立即重新应用。",
    "사람 검출용 YOLO 포즈 모델. n(빠름) < s < m(정확). 처음 사용 시 자동으로 "
    "내려받습니다. (--model)": "用于检测人物的 YOLO 姿态模型。n（快）< s < m（准）。"
    "首次使用时自动下载。(--model)",
    "파일…": "文件…",
    "검출 모델": "检测模型",
    "검출 해상도. 4K처럼 사람이 작게 나오는 영상은 1280 이상을 권장합니다. "
    "(--imgsz)": "检测分辨率。像 4K 这样人物显得较小的视频，建议 1280 以上。(--imgsz)",
    "분석 해상도": "分析分辨率",
    "N 프레임마다 한 번만 분석해 속도를 높입니다. 사이 프레임은 보간됩니다. "
    "(--analysis-stride)": "每 N 帧只分析一次以提高速度，中间的帧通过插值补全。(--analysis-stride)",
    "분석 간격": "分析间隔",
    "출력 폴더의 .cache에 분석 결과를 저장해 두고, 같은 영상은 다시 분석하지 "
    "않습니다. (해제 시 --no-cache)": "将分析结果保存在输出文件夹的 .cache 中，同一视频不再重复"
    "分析。（取消勾选时为 --no-cache）",
    "저장된 분석 결과가 있어도 처음부터 다시 검출합니다. (--reanalyze)": "即使已有保存的分析结果，"
    "也从头重新检测。(--reanalyze)",
    "레거시(단일 패스) 방식 사용": "使用旧版（单遍）方式",
    "이전 버전의 처리 방식입니다. 한 명이 나오는 영상 비교용으로 남겨 두었습니다. "
    "(--legacy)": "早期版本的处理方式，保留用于单人视频的对比。(--legacy)",
    "여러 명·관객이 있는 영상에는 기본(멀티 댄서) 방식을 권장합니다. "
    "레거시 방식은 오디오를 넣지 않습니다.": "对于多人或有观众的视频，建议使用默认（多舞者）方式。"
    "旧版方式不包含音频。",
    "레거시 설정": "旧版设置",
    "특정 ID만": "仅指定 ID",
    "이 ID의 사람만 처리합니다. (--person-id)": "只处理该 ID 的人物。(--person-id)",
    "인물 ID": "人物 ID",
    "검출 신뢰도 하한 (--confidence)": "检测置信度下限 (--confidence)",
    "검출 신뢰도": "检测置信度",
    "동시에 추적할 최대 인원 (--max-persons)": "同时跟踪的最多人数 (--max-persons)",
    "최대 인원": "最多人数",
    "겹친 검출을 하나로 볼 IoU 기준 (--iou-threshold)": "将重叠检测视为同一目标的 IoU 阈值 "
    "(--iou-threshold)",
    "겹침 기준 (IoU)": "重叠阈值 (IoU)",
    "N 프레임씩 건너뛰며 처리 (0 = 전부) (--frame-skip)": "每次跳过 N 帧处理（0 = 全部处理）"
    "(--frame-skip)",
    "프레임 건너뛰기": "跳帧",
    "전신 판단 기준: 화면 높이 대비 사람 키 비율 (--min-body-height-ratio)": "全身判断标准："
    "人物身高与画面高度之比 (--min-body-height-ratio)",
    "최소 키 비율": "最低身高比例",
    "사람이 안 보여도 추적을 유지할 프레임 수 (--active-track-window)": "人物不可见时仍保持跟踪的"
    "帧数 (--active-track-window)",
    "추적 유지": "跟踪保持",
    "이 이상 놓치면 추적을 종료 (--max-missed-frames)": "丢失超过此帧数则结束跟踪 "
    "(--max-missed-frames)",
    "최대 미검출": "最多丢失帧数",
    "추적 매칭 비용 기준. 클수록 느슨하게 매칭 (--cost-threshold)": "跟踪匹配代价阈值。"
    "越大匹配越宽松 (--cost-threshold)",
    "매칭 비용 기준": "匹配代价阈值",
    "레거시 방식용 YOLO 검출 모델 (--legacy-model)": "旧版方式使用的 YOLO 检测模型 "
    "(--legacy-model)",
    "YOLO 포즈 모델 선택": "选择 YOLO 姿态模型",
    "PyTorch 모델 (*.pt)": "PyTorch 模型 (*.pt)",
    "그룹샷도 만들기 (모든 댄서를 한 화면에)": "同时生成合影镜头（所有舞者同框）",
    "모든 영상을 원본 전체 길이로 (편집용 동기화)": "所有视频保持原片完整长度（便于同步剪辑）",
    "원본 오디오 포함": "包含原视频音频",
    "디버그 영상 만들기 (검출 결과·카메라 영역 표시)": "生成调试视频（显示检测结果和取景范围）",
    "분석 결과 캐시 사용": "使用分析缓存",
    "캐시를 무시하고 다시 분석": "忽略缓存并重新分析",
    "전신이 보이는 사람만 추적": "只跟踪全身可见的人物",
    "전체 화면": "整个画面",
    " 초": " 秒",
    " 명": " 位",
    " 프레임마다": " 帧一次",
    " 프레임": " 帧",
    # ---- preferences
    "환경설정": "偏好设置",
    "시작할 때 마지막으로 작업한 영상 다시 열기": "启动时重新打开上次处理的视频",
    "일반": "常规",
    "언어를 바꾸면 창이 바로 새 언어로 다시 표시됩니다.": "更改语言后，窗口会立即以新语言重新显示。",
    "영상이 있는 폴더 안의 '{folder}' 폴더": "视频所在文件夹中的“{folder}”文件夹",
    "항상 이 폴더에 저장:": "始终保存到此文件夹：",
    "결과를 모아 둘 폴더": "集中存放结果的文件夹",
    "영상을 다 만들면 출력 폴더 열기": "视频生成完成后打开输出文件夹",
    "작업이 끝나면 알림 (알림음, 작업 표시줄/Dock 아이콘 깜빡임)": "任务结束时提醒"
    "（提示音、任务栏/Dock 图标闪烁）",
    "출력": "输出",
    "작업 중에는 컴퓨터가 잠자기 모드로 들어가지 않게 하기": "处理期间防止电脑进入睡眠",
    "긴 영상을 처리하는 도중 컴퓨터가 잠들면 작업이 멈춥니다. 화면은 꺼질 수 "
    "있습니다.": "处理长视频时如果电脑进入睡眠，任务会中断。屏幕仍可能关闭。",
    "작업": "处理",
    "폴더": "文件夹",
    "기본값 복원": "恢复默认值",
    "새 영상을 열 때 기본 출력 폴더:": "打开新视频时的默认输出文件夹：",
    # ---- stage area dialog
    "무대 영역 지정": "指定舞台区域",
    "마우스로 드래그해서 <b>댄서가 서 있는 무대 영역</b>을 지정하세요. "
    "발 위치(사람 박스의 아래쪽 중앙)가 이 영역 밖인 사람은 무시됩니다. "
    "관객이 많은 영상에서는 무대 바닥선 바로 아래까지만 지정하면 효과적입니다.": "用鼠标拖动，"
    "框出<b>舞者所在的舞台区域</b>。脚的位置（人物框底部中点）在此区域之外的人将被忽略。"
    "观众较多的视频中，将区域设到舞台地面线稍下方效果较好。",
    "하단 15% 제외": "排除底部 15%",
    "영역 해제 (전체 화면)": "清除区域（整个画面）",
    "영역: 전체 화면": "区域：整个画面",
    "영역: {roi}": "区域：{roi}",
}

CATALOGS: dict[str, dict[str, str]] = {"en": EN, "zh": ZH}
