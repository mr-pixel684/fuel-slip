[app]

# 앱 이름 및 패키지 정보
title = FuelSlip
package.name = fuelslip
package.domain = org.fuelslip

# 소스 경로 및 포함할 파일 확장자
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,ttf,json

# 앱 버전
version = 1.0

# 필요한 파이썬 패키지
requirements = python3,kivy==2.3.0,pillow,pyjnius,android

# 화면 방향 (세로 고정)
orientation = portrait
fullscreen = 0

# 안드로이드 권한 (이미지 저장 및 공유용)
android.permissions = WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE,READ_MEDIA_IMAGES

# 안드로이드 SDK / NDK 설정
android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a
android.accept_sdk_license = True

# python-for-android 안정 버전 고정 (Python 3.11 + Kivy 2.3.0 호환)
p4a.branch = v2024.01.21

# 기타
log_level = 2
warn_on_root = 1

[buildozer]
log_level = 2
warn_on_root = 1
