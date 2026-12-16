# 모바일 유류 거래명세표 Android APK 빌드 가이드

이 폴더의 파일들을 GitHub 저장소에 올리면 무료 클라우드(GitHub Actions)에서 자동으로 `.apk` 설치 파일을 만들어 줍니다.

## 1. GitHub에 올리기
1. GitHub(https://github.com)에 로그인하고 **New repository**를 눌러 새 저장소(예: `fuel-slip`)를 만듭니다.
2. 이 압축을 푼 폴더에 이미 가지고 계신 `NanumGothic.ttf` 파일을 같이 넣은 뒤, 모든 파일(`main.py`, `NanumGothic.ttf`, `buildozer.spec`, `.github` 폴더 포함)을 저장소에 업로드(또는 `git push`)합니다.
   - 주의: `.github/workflows/build_apk.yml` 파일이 반드시 포함되어야 자동 빌드가 돌아갑니다.

## 2. APK 다운로드
1. GitHub 저장소 상단의 **Actions** 탭을 누릅니다.
2. **Build Android APK** 작업이 초록색 체크 표시로 끝나면(약 10~15분 소요) 클릭해서 들어갑니다.
3. 맨 아래 **Artifacts** 항목에 있는 `fuelslip-apk`를 눌러 다운로드하고 압축을 풉니다.

## 3. 안드로이드 폰에 설치
1. 다운받은 `.apk` 파일을 안드로이드 폰으로 옮겨서 실행합니다.
2. "출처를 알 수 없는 앱 설치" 허용 후 설치하면 완료!
