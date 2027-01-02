[app]
title = Photo2Doc
package.name = photo2doc
package.domain = org.photo2doc
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
source.exclude_dirs = tests, bin, venv, .venv, .buildozer, .git, .github
version = 0.2.0

icon.filename = %(source.dir)s/icon.png
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #1B7AC6

requirements = python3,kivy,requests,pillow,urllib3,certifi,charset-normalizer,idna

orientation = portrait
fullscreen = 0

android.permissions = android.permission.INTERNET,android.permission.READ_MEDIA_IMAGES,(name=android.permission.READ_EXTERNAL_STORAGE;maxSdkVersion=32),(name=android.permission.WRITE_EXTERNAL_STORAGE;maxSdkVersion=29)
android.api = 34
android.minapi = 21
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = False
android.release_artifact = apk

p4a.branch = develop

[buildozer]
log_level = 2
warn_on_root = 1
