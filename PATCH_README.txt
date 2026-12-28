ID付き領域追跡の初期実装パッチ

このZIP内のファイルを、既存プロジェクトの同じ相対パスに上書き・追加してください。
- 追加: core/region_tracker.py
- 更新: core/pipeline.py, server/main.py, web/app.js, README.md
- 追加: tests/test_region_tracker.py

.env、.venv、.git は含めていません。これらは既存プロジェクト側で維持してください。
適用後はプロジェクトのルートで `python -m pytest -q` を実行してください。
