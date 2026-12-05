# 쇼츠 비디오 메이커 — 데스크톱 앱 (Windows · macOS)

개발자: 서도영 (Do-young Seo) · <https://github.com/nalutbae> · nalutbae@gmail.com ·
비상업적 이용 무료 ([LICENSE](../LICENSE))

가로로 찍은 춤 영상에서 **댄서별 세로 쇼츠(9:16)** 를 자동으로 만드는 데스크톱 프로그램입니다.
Windows와 macOS(Apple Silicon)에서 같은 코드로 동작합니다.
여러 명이 함께 추는 영상, 무대 앞에 관객이 많은 영상도 처리합니다.

처리 엔진은 `../cli/src`를 그대로 사용하므로 CLI(`cli/scripts/process_video.py`)와
**기능과 결과가 완전히 같습니다.** CLI의 모든 옵션이 화면에 있습니다(아래 대응표 참고).

## 설치 · 실행 — Windows

### 방법 1: 설치 파일(배포용) 만들기

Python이 없는 PC에 나눠 줄 **설치 파일(setup.exe) 하나**를 만듭니다. Python 3.9 이상과
[Inno Setup 6.3+](https://jrsoftware.org/isinfo.php)(`winget install JRSoftware.InnoSetup`)가
설치된 Windows PC에서 한 번 빌드합니다.

```bat
cd gui
build_windows.bat                  :: CPU 버전
build_windows.bat cuda             :: NVIDIA GPU 버전 (용량이 훨씬 큼, 처리 속도 빠름)
build_windows.bat nowatermark      :: 워터마크 없는 버전 (cuda와 함께 써도 됨)
```

결과: `gui\dist\ShortsVideoMaker-<버전>-windows-x64[-cuda][-nowatermark]-setup.exe`

이 파일 하나만 전달하면 됩니다. 받는 쪽은 더블클릭해 설치하고 시작 메뉴(또는 바탕 화면)의
"Shorts Video Maker"로 실행합니다.

- 관리자 권한 없이 사용자 폴더(`%LOCALAPPDATA%\Programs\ShortsVideoMaker`)에 설치되며, 설치
  화면에서 "모든 사용자용 설치"도 고를 수 있습니다. 설치 화면은 Windows 언어에 맞춰 한국어 등으로
  나옵니다.
- 사용권(LICENSE) 동의, 시작 메뉴·바탕 화면 바로 가기, 설치 후 바로 실행, [설정 → 앱]에서 제거가
  지원됩니다. 새 버전 설치 파일을 실행하면 기존 설치가 업데이트됩니다.
- ffmpeg와 기본 모델이 함께 들어 있어 따로 설치할 것이 없습니다. 설치 폴더에 사용자 안내
  `README.txt`(`packaging\windows\README.txt`)도 들어갑니다.
- 코드 서명을 하지 않은 설치 파일이라 처음 실행할 때 SmartScreen 경고가 나오며,
  [추가 정보 → 실행]으로 열 수 있습니다.
- CUDA 버전은 설치 파일 하나에 담기에는 너무 커서 `-setup.exe`와 `-setup-1.bin` 등이 함께
  만들어집니다. 같은 폴더에 두고 함께 전달하세요.
- 설치 프로그램 설정: `packaging\windows\installer.iss`. 빌드용 Python은 `set PYTHON=...`,
  Inno Setup 위치는 `set ISCC=...\ISCC.exe`로 지정할 수 있습니다.

### 방법 1-1: Windows PC 없이 GitHub Actions로 빌드

`.github/workflows/build-windows.yml`이 GitHub의 Windows 서버에서 같은 빌드를 하고, 만든 설치
파일로 조용히 설치 → 셀프 테스트 → 제거까지 검사합니다.

- 저장소의 **Actions → Build Windows app → Run workflow**에서 워터마크/CUDA 여부를 고르고 실행
  (명령줄: `gh workflow run build-windows.yml -f watermark=true -f cuda=false`)
  → 완료 후 실행 결과 페이지의 **Artifacts**에서 받습니다(30일 보관, GitHub이 ZIP으로 묶어
  주므로 풀면 setup.exe가 나옴).
- `v0.2.0` 같은 태그를 push하면 워터마크 있는 CPU 버전 setup.exe가 GitHub Release에 그대로
  첨부되어, 사용자에게 Release 링크만 주면 됩니다.

### 방법 2: 소스에서 바로 실행

Python 3.9 이상이 설치되어 있다면 `gui\run_gui.bat`을 더블클릭합니다. 처음 한 번은 필요한
패키지를 설치하느라 몇 분 걸립니다.

NVIDIA GPU를 쓰려면 처음 실행 전에 CUDA용 PyTorch를 먼저 설치하세요.

```bat
cd gui
py -3 -m venv .venv
.venv\Scripts\pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124
.venv\Scripts\pip install -r requirements.txt
run_gui.bat
```

## 설치 · 실행 — macOS

Apple Silicon(M1 이후) Mac이 필요합니다. 분석에는 Mac의 GPU(MPS)를 자동으로 사용합니다.
Intel Mac은 최신 PyTorch가 지원하지 않습니다.

최소 macOS 버전은 함께 묶이는 라이브러리가 정합니다. 현재 빌드(PyTorch 2.15, OpenCV 5.1)는
**macOS 15 이상**이며, 빌드할 때 자동으로 계산되어 앱 정보(Info.plist)에 기록됩니다. 그보다
오래된 macOS에서는 "이 앱을 사용하려면 새 버전의 macOS가 필요합니다"라는 안내가 나옵니다.
macOS 14를 지원해야 한다면 빌드 전에 `.venv-build`에서 `pip install "opencv-python<5"`를
실행하세요.

### 방법 1: 앱(배포용) 만들기

Python 3.9 이상과 Xcode 명령줄 도구(`xcode-select --install`)가 있는 Mac에서 빌드합니다.

```bash
cd gui
./build_macos.sh
./build_macos.sh --no-watermark   # 워터마크 없는 버전 (DMG 이름 끝에 -nowatermark)
# 특정 Python으로 빌드: PYTHON=/opt/homebrew/bin/python3.12 ./build_macos.sh
```

python.org 또는 Homebrew의 Python을 권장합니다. pyenv로 설치한 Python은 `xz`(lzma) 없이
빌드된 경우가 있는데, 그러면 torchvision이 빠져 앱에서 사람 검출이 되지 않습니다. 빌드
스크립트가 시작할 때 이를 검사해 알려 줍니다.

테스트 → 앱 묶기 → 서명 → 앱 안에서 자체 점검(모델·추적기·YOLO·ffmpeg) → 디스크 이미지
순서로 진행되며 다음 두 파일이 만들어집니다(약 800 MB, 압축 이미지는 그보다 작음).

- `gui/dist/Shorts Video Maker.app`
- `gui/dist/ShortsVideoMaker-<버전>-macOS-arm64.dmg`: 받는 쪽은 열어서 앱을
  `Applications` 폴더로 끌어 넣으면 됩니다. ffmpeg와 기본 모델이 들어 있습니다.

**다른 Mac에 배포할 때 (Gatekeeper)**

- 기본 빌드는 *ad-hoc 서명*이라 빌드한 Mac에서는 바로 열리지만, 인터넷으로 받은 다른 Mac에서는
  "확인되지 않은 개발자" 경고와 함께 열리지 않습니다. 받는 쪽에서 한 번 열기를 시도한 뒤
  **시스템 설정 → 개인정보 보호 및 보안 → "그래도 열기"** 를 누르면 이후에는 그냥 열립니다.
  (macOS 15부터는 Control-클릭 → 열기로는 우회되지 않습니다.)
- 경고 없이 배포하려면 Apple Developer Program의 *Developer ID Application* 인증서로 서명하고
  공증(notarization)을 받습니다. 공증 자격 증명은 한 번만 저장해 두면 됩니다.

  ```bash
  xcrun notarytool store-credentials shorts-notary \
      --apple-id <Apple ID> --team-id <TEAMID> --password <앱 암호>
  CODESIGN_IDENTITY="Developer ID Application: 이름 (TEAMID)" \
  NOTARY_PROFILE=shorts-notary ./build_macos.sh
  ```

  PyTorch에 필요한 Hardened Runtime 예외는 `entitlements.plist`에 들어 있습니다.

### 방법 2: 소스에서 바로 실행

Finder에서 `gui/run_gui.command`를 더블클릭합니다(처음 한 번은 패키지 설치로 몇 분 걸림).
터미널에서는 `cd gui && ./run_gui.command`.

### macOS에서 달라지는 점

- 영상 파일을 Dock의 앱 아이콘에 끌어 놓거나, Finder에서 영상 파일을 Control-클릭 →
  **다음으로 열기 → Shorts Video Maker**로 바로 열 수 있습니다.
- 메뉴의 **정보**, **설정…(⌘,)**, **종료(⌘Q)** 는 앱 메뉴(Shorts Video Maker)에 있고,
  단축키는 Ctrl 대신 ⌘입니다(⌘O: 영상 열기).
- 화면은 macOS 기본 모양을 따르고, 다크 모드도 시스템 설정을 따릅니다.

## 워터마크

만들어지는 모든 쇼츠 영상의 왼쪽 아래에 "nalutbae"가 작고 반투명하게 들어갑니다(디버그 영상과
미리보기 사진에는 없음). 프로그램 안에는 이를 끄는 설정이 없고, **빌드할 때만** 뺄 수 있습니다.

- macOS: `./build_macos.sh --no-watermark`
- Windows: `build_windows.bat nowatermark` (또는 `--no-watermark`)

빌드 스크립트가 PyInstaller에 `SHORTS_WATERMARK=0`을 넘기면, 빌드 설정이 `WATERMARK = False`가 든
`shorts_build_flags` 모듈을 만들어 앱에 넣습니다. 이 모듈은 매 빌드마다 새로 만들어지므로 이전 빌드의
선택이 남지 않습니다. 빌드 마지막의 자체 점검이 앱의 워터마크 상태(`watermark ON/OFF`)가 옵션과
같은지 확인합니다. 소스에서 실행할 때는 항상 워터마크가 들어갑니다.

## 언어 · 환경설정 · 도움말

- **언어**: 한국어(기본), English, 简体中文. 메뉴 **설정 → 언어** 또는 **환경설정**에서 바꾸면 창이
  바로 새 언어로 다시 그려집니다. 열어 둔 영상, 분석 결과, 결과 목록은 그대로 유지됩니다.
- **환경설정**(메뉴 **설정 → 환경설정…**, macOS ⌘,): 언어, 시작할 때 마지막 영상 다시 열기, 기본
  출력 폴더(영상 옆 `shorts_output` / 항상 지정한 폴더), 완료 후 출력 폴더 열기, 완료 알림(소리,
  작업 표시줄·Dock 아이콘), 작업 중 잠자기 방지, 모델·로그 폴더 열기.
- **사용 방법**(메뉴 **도움말 → 사용 방법**, F1): 영상에 익숙하지 않은 사람을 위한 상세 안내서. 용어
  설명, 촬영 요령, 단계별 따라 하기, 모든 옵션 설명, 문제 해결, 자주 묻는 질문을 세 언어로 담았습니다
  (`assets/help/guide_*.html`).
- **정보**(메뉴 **도움말 → 쇼츠 비디오 메이커 정보**): 버전, 개발자(서도영, GitHub, 이메일),
  라이선스(비상업적 이용 무료), 사용된 오픈 소스 구성 요소, 워터마크 상태.

## 사용 방법

1. **입력 영상**을 고르거나 창에 끌어다 놓습니다. 출력 폴더는 자동으로
   `영상폴더\shorts_output`으로 정해지며 바꿀 수 있습니다.
2. **① 분석 · 댄서 찾기**를 누릅니다. 영상 전체에서 사람을 찾아 추적하고 관객을 걸러 냅니다.
   - 4K 3분 영상 기준 CPU에서 수십 분, GPU에서 수 분이 걸립니다.
   - 분석 결과는 출력 폴더의 `.cache`에 저장되어 같은 영상은 다음부터 즉시 열립니다.
3. 미리보기에서 **댄서 번호(왼쪽부터 0, 1, 2…)** 를 확인하고 만들 댄서를 체크합니다.
   색 박스가 댄서, 회색 박스는 제외된 사람(관객 등)입니다.
   - 관객이 섞였거나 댄서가 빠졌다면 **댄서 선별** 탭에서 댄서 수, 최소 등장 비율,
     무대 영역을 조정하고 **선별 다시 적용**을 누릅니다. 분석은 다시 하지 않습니다.
4. **② 쇼츠 만들기**를 누르면 댄서별 영상이 원본 오디오와 함께 저장됩니다. 결과 탭에서 파일을
   더블클릭하면 바로 재생됩니다.

분석을 건너뛰고 바로 ②를 눌러도 됩니다. 이 경우 분석부터 진행한 뒤 모든 댄서를 만듭니다.
카메라 움직임, 화질 같은 출력 설정은 분석을 다시 하지 않고 바꿔서 다시 만들 수 있습니다.
**취소**하면 만들던 파일만 지워지고, 이전에 완성한 결과는 그대로 남습니다.

### 결과 파일

| 파일 | 내용 |
| --- | --- |
| `<영상>_dancer_<N>.mp4` | 댄서별 세로 영상 |
| `<영상>_group.mp4` | 모든 댄서를 함께 담은 영상 (그룹샷 선택 시) |
| `<영상>_dancers.jpg` | 댄서 번호 미리보기 |
| `<영상>_dancers.json` | 댄서별 통계 (등장 구간, 점수 등) |
| `<영상>_debug.mp4` | 검출 결과와 카메라 영역을 표시한 확인용 영상 (디버그 선택 시) |

## 화면 옵션과 CLI 옵션 대응표

| 탭 | 화면 항목 | CLI 옵션 |
| --- | --- | --- |
| 파일 | 입력 영상 / 출력 폴더 | `video_path` / `--output-dir` |
| 출력·카메라 | 출력 해상도 | `--width`, `--height` |
| | 카메라 모드 (따라가기 / 다이내믹 줌) | `--disable-zoom` / `--enable-zoom` |
| | 여백 비율 / 줌 배율 | `--padding-ratio` / `--zoom-factor` |
| | 이동 부드러움 / 줌 부드러움 | `--smoothing` / `--zoom-smoothing` |
| | 그룹샷 / 전체 길이 | `--group-shot` / `--full-length` |
| | 원본 오디오 포함 / 디버그 영상 | `--no-audio`(해제 시) / `--debug-video` |
| | 화질(CRF) / 인코딩 속도 | `--crf` / `--preset` |
| 댄서 선별 | 댄서 수 (자동 / 직접) | `--num-dancers` |
| | 최소 등장 비율 | `--min-coverage` |
| | 무대 영역 (마우스로 지정) | `--roi` |
| | 댄서 목록 체크 | `--dancer-id` |
| 분석 | 검출 모델 / 분석 해상도 / 분석 간격 | `--model` / `--imgsz` / `--analysis-stride` |
| | 캐시 사용 / 다시 분석 | `--no-cache`(해제 시) / `--reanalyze` |
| 레거시 모드 | 레거시 방식 사용 | `--legacy` |
| | 인물 ID, 검출 신뢰도, 최대 인원, 겹침 기준, 프레임 건너뛰기, 전신만, 최소 키 비율, 추적 유지, 최대 미검출, 매칭 비용 기준, 검출 모델 | `--person-id`, `--confidence`, `--max-persons`, `--iou-threshold`, `--frame-skip`, `--require-full-body`, `--min-body-height-ratio`, `--active-track-window`, `--max-missed-frames`, `--cost-threshold`, `--legacy-model` |

## 파일 위치

창을 닫을 때 마지막 설정이 저장되어 다음 실행 때 복원됩니다. 앱에 기본 모델이 들어 있으며,
다른 모델(`yolov8s-pose.pt` 등)은 처음 사용할 때 모델 폴더로 자동으로 내려받습니다. 인터넷이
안 되는 컴퓨터에서는 모델 폴더에 `.pt` 파일을 직접 복사해 넣으세요. 메뉴의
**도구 → 모델 폴더 열기**로 바로 열 수 있습니다.

| | Windows | macOS |
| --- | --- | --- |
| 설정 | 레지스트리 `HKCU\Software\nalutbae\ShortsVideoMaker` | `~/Library/Preferences/com.nalutbae.ShortsVideoMaker.plist` |
| 데이터 폴더 | `%LOCALAPPDATA%\ShortsVideoMaker` | `~/Library/Application Support/ShortsVideoMaker` |
| 모델 | 데이터 폴더`\models` | 데이터 폴더`/models` |
| 로그 | 데이터 폴더`\shorts_video_maker.log` | 데이터 폴더`/shorts_video_maker.log` |

분석·렌더링 중에는 컴퓨터가 잠자기 모드로 들어가지 않습니다(화면은 꺼질 수 있음).

## 문제 해결

| 증상 | 해결 |
| --- | --- |
| 하단 상태줄에 "ffmpeg를 찾지 못했습니다" | `pip install imageio-ffmpeg`. 실행 파일 버전에는 이미 포함되어 있습니다. 없으면 오디오 없이 저장됩니다. |
| 영상이 열리지 않음 (경로에 한글) | Windows에서는 짧은 경로(8.3 이름)로 자동 변환합니다. 그래도 안 되면 영상을 영문 이름 폴더로 옮겨 주세요. |
| 관객이 댄서로 잡힘 | 댄서 선별 탭에서 무대 영역 지정(예: "하단 15% 제외") 또는 댄서 수를 직접 지정 |
| 댄서 한 명이 빠짐 | 최소 등장 비율을 낮추거나 댄서 수를 직접 지정 |
| 분석이 너무 느림 | 분석 간격을 2로 설정하거나 GPU 버전 사용 |
| macOS: "확인되지 않은 개발자" / "손상되었기 때문에 열 수 없습니다" | 위의 Gatekeeper 안내 참고. 직접 빌드한 앱이라면 `xattr -dr com.apple.quarantine "/Applications/Shorts Video Maker.app"` |
| 앱이 시작되지 않음 | 앱 안의 자체 점검 실행: Windows `ShortsVideoMaker.exe --self-test`, macOS `"/Applications/Shorts Video Maker.app/Contents/MacOS/ShortsVideoMaker" --self-test`. 결과는 데이터 폴더의 `self_test.txt` |

## 개발

```bash
cd gui
pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen pytest    # 화면 없이 GUI 테스트 (Windows: set QT_QPA_PLATFORM=offscreen)
python main.py                      # 실행
```

| 파일 | 역할 |
| --- | --- |
| `shorts_gui/main_window.py` | 메인 창: 분석 → 댄서 선택 → 렌더 흐름, 진행률, 결과 |
| `shorts_gui/options_form.py` | 옵션 폼 ↔ `RunOptions` 대응 |
| `shorts_gui/preferences.py` | 환경설정 값(`Preferences`)과 환경설정 창 |
| `shorts_gui/dialogs.py` | 정보 창, 사용 방법 창 |
| `shorts_gui/i18n.py`, `translations.py` | 화면 언어: `tr("한국어 문장")` → 영어/중국어 |
| `shorts_gui/widgets.py` | 미리보기, 무대 영역(ROI) 지정 창 |
| `shorts_gui/worker.py` | 백그라운드 작업 스레드, 취소, 로그 전달 |
| `shorts_gui/paths.py` | `cli/src` 연결, 모델/데이터 폴더, 모델 다운로드 |
| `shorts_gui/app.py` | 시작, 로그, macOS 파일 열기 이벤트, `--self-test` |
| `shorts_gui/power.py` | 작업 중 잠자기 방지 (macOS `caffeinate`, Windows API) |
| `shorts_gui/selftest.py` | 설치 자체 점검 |
| `shorts_video_maker.spec` | PyInstaller 빌드 설정 (Windows `.exe` / macOS `.app` 공용) |
| `build_windows.bat`, `build_macos.sh` | 플랫폼별 빌드 스크립트 |
| `entitlements.plist` | macOS Developer ID 서명용 Hardened Runtime 예외 |
| `assets/` | 앱 아이콘 (`make_icons.py`로 다시 생성: png, ico, icns), `help/` 사용 안내서 |

### 화면 문구 추가 · 번역

화면에 보이는 문구는 한국어로 쓰고 `tr()`로 감쌉니다. 값이 들어가면 `tr("댄서 {n}명", n=3)`처럼
이름 있는 자리표시자를 씁니다. 그다음 `translations.py`의 `EN`과 `ZH`에 같은 문장을 추가하세요.
`tests/test_i18n.py`가 빠진 번역, 자리표시자 불일치, `tr()`로 감싸지 않은 한국어 문구, 쓰이지 않는
번역을 잡아냅니다. 사용 안내서를 고칠 때는 세 언어 파일의 장(`<a name>`) 구성을 똑같이 유지하세요.
