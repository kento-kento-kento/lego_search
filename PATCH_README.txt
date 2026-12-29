対象部品認識パッチ（Brickognize連携）

■ 適用方法
1. FastAPIサーバーを停止する。
2. このZIPを LEGO_Temporal_Search のルートフォルダへ展開する。
3. フォルダ構成を維持して、既存ファイルを上書きする。
4. サーバーを再起動する。

■ 変更・追加ファイル
- server/main.py
- recognition/target_recognition.py（新規）
- web/app.js
- web/index.html
- web/styles.css
- tests/test_target_recognition.py（新規）
- README.md

recognition/brickognize.py、core/region_tracker.py、core/pipeline.py は変更していません。

■ 操作
1. スマートフォンでアプリを開き、対象部品（例：3039）を他のブロックから離して置く。
2. カメラを開始する。
3. 「対象部品を認識」を押す。
4. 認識成功時、対象部品のIDと追跡IDが表示され、対象部品の枠だけが優先表示される。
5. 対象が他の領域と結合した／一時的に見えなくなった場合、対象IDに対応する推定範囲を表示する。

■ 制約
- Brickognizeには前景分割で得た領域の切り出し画像を送る。最大8領域を順に照合する。
- 認識時は対象部品を他の部品から離して置くこと。領域分割で複数部品が1領域に結合すると、APIも複数部品を含む画像を受け取るため認識に失敗しやすい。
- Brickognizeへ候補領域の画像が送信される。外部サービスへの画像送信を許容できる画像だけで試験する。
- Brickognizeの類似度は確定的な正解判定ではない。誤認識の可能性がある。
- 対象IDを追跡する仕組みは既存の画像領域トラッカーに依存する。遮蔽後の同一性維持を保証するものではない。
- 青い枠は一定速度を仮定した画像座標上の探索仮説であり、実際の隠れた位置を保証しない。

■ テスト
このパッチを作成した環境では、次の対象テスト8件が通過した。
python -m pytest -q tests/test_region_tracker.py tests/test_segmentation.py tests/test_target_recognition.py

アップロードされたZIPには evaluation/metrics.py が含まれていなかったため、ZIP全体の pytest は tests/test_metrics.py の import 時点で停止した。手元のプロジェクトに evaluation フォルダがある場合は、そちらを含めて python -m pytest -q を実行すること。
