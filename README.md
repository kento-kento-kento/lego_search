# LEGO Temporal Search Prototype

LEGO部品を袋から取り出す過程の映像を蓄積し、取り出し後に一部または全部が隠れた対象部品タイプの探索候補領域を絞り込めるかを調べるための研究用プロジェクトです。

> **重要:** このリポジトリは初期スキャフォールドです。現時点で動作するのは、スマートフォン／PCのカメラ映像転送と、単純な前景領域分割のプレビューまでです。Brickognize識別、複数対象追跡、ArUco座標変換の統合、遮蔽後推定、最終候補順位付けは部品単位の実装を置いていますが、エンドツーエンドの研究システムとして完成・検証済みではありません。

## 1. ディレクトリ

```text
server/          FastAPIとWebSocket受信
web/             スマートフォン用ブラウザUI
core/            画像処理、校正、追跡、推定アルゴリズム
recognition/     Brickognize APIクライアント
evaluation/      評価指標とCSV集計
scripts/         開発起動・ArUcoマーカー生成
 tests/          単体テスト
data/            マーカー、実験ログ、画像の保存先（raw画像はGitに含めない）
docs/            実験手順
```

## 2. Windows / VS Code セットアップ

PowerShellでリポジトリのルートを開き、次を実行します。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env` の `APP_ACCESS_TOKEN` を推測されにくい値に変更します。`.env` はGitにコミットしないでください。

起動：

```powershell
python -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload
```

PCのブラウザで `http://localhost:8000` を開き、トークンを入力して「カメラ開始・接続」を押します。PC上のlocalhostはブラウザのセキュアコンテキストとして扱われるため、開発時のカメラ確認ができます。

## 3. スマートフォンでの確認

スマートフォンのSafariからPCのLAN IPへ `http://192.168...:8000` とアクセスするだけでは、ブラウザのカメラAPIが利用できない場合があります。`getUserMedia()` はHTTPS等のセキュアコンテキストを必要とします。

スマートフォン試験では、HTTPSで配信できる開発用トンネル（例：Cloudflare Tunnelの一時URL）または端末が信頼する証明書を用いたHTTPS/WSS環境を用意してください。トンネルを使う場合は、アクセス可能なURLを第三者へ公開しないこと、`.env` にアクセストークンを設定すること、試験終了後にトンネルを停止することを徹底します。トンネルはPCの開発サーバーを外部から到達可能にするため、認証なしでの公開は避けてください。

## 4. 現時点の動作確認

- `/health` が `{"status":"ok"...}` を返す。
- ブラウザ画面に背面カメラの映像が表示される。
- WebSocket経由でJPEGフレームがPCに送信される。
- 単純な二値化で抽出された領域に矩形が表示される。

現段階の二値化は、明るい背景と暗い物体の分離を確認するだけのベースラインです。白色部品、背景に近い色の部品、接触・重なりで連結した部品は正しく分離できない場合があります。

## 5. Brickognizeによる対象部品の指定

1. スマートフォンでカメラを開始します。
2. 探したい部品を他の部品から離して置きます。
3. 対象部品ID欄に `3039` などの部品番号を入力します。
4. 「対象部品を認識」を押します。
5. サーバーは前景領域を個別に切り出し、最大8領域を順番にBrickognize `/predict/parts/` へ送信します。
6. 指定IDと一致し、設定した類似度しきい値以上の候補が得られた場合、その領域の追跡IDを対象IDとして保持します。

Brickognizeは「1部品を切り出した画像」を識別するAPIです。複数部品が密集した全景を直接渡して全ての部品を検出する用途ではありません。APIへ送信する画像は各候補領域の切り出し画像です。APIの応答は候補と類似度であり、誤認識の可能性があります。

対象部品の認識後は、対象の追跡IDに対応する枠を優先表示します。対象が結合領域に含まれた場合や一時的に検出できなくなった場合は、既存の移動予測に基づく青い探索範囲を表示します。この予測は画像座標上の仮説であり、遮蔽や実位置を確定するものではありません。

認識に失敗する場合は、対象部品を他の部品から離し、背景とのコントラストを確保して再試行してください。現在の前景分割は単純な二値化のため、接触した部品や背景に近い色の部品を個別領域にできない場合があります。

## 6. ArUcoマーカー

依存パッケージのインストール後に生成します。

```powershell
python scripts/generate_markers.py
```

`data/markers/aruco_0.png` ～ `aruco_3.png` を同じ実寸で印刷し、作業領域の四隅に配置します。現在の座標は `core/calibration.py` の `DEFAULT_MARKER_LAYOUT_MM` に設定されています。実際の配置寸法に合わせて更新してください。マーカーが4個見えないフレームでは、現実装のホモグラフィ推定は成立しません。

また、ホモグラフィは机面上の平面座標変換です。部品が机面から浮いて積まれている場合は視差が生じるため、変換座標は厳密な3次元位置ではなく、探索範囲を示す近似値として扱います。

## 7. テスト

```powershell
python -m pytest
```

## 8. Git / Git Graph の運用

VS Codeで `mhutchie.git-graph` を推奨拡張機能として提示します。左側のソース管理ビュー、またはコマンドパレットの `Git Graph: View Git Graph` からコミット履歴を確認します。

**機能単位で小さくコミット**します。例：

```powershell
git status
git add server web
git commit -m "feat: stream phone camera frames"

git add core/segmentation.py tests/test_segmentation.py
git commit -m "feat: add foreground segmentation baseline"
```

次のような単位を推奨します。

1. `docs: add research plan and experiment protocol`
2. `feat: add FastAPI websocket camera stream`
3. `feat: add foreground segmentation preview`
4. `feat: add ArUco tabletop calibration`
5. `feat: integrate Brickognize crop recognition`
6. `feat: add target optical-flow tracking`
7. `feat: estimate and rank hidden-target pile regions`
8. `test: add offline evaluation and trial metrics`

この配布物には、生成した初期ファイルを区別するためのコミット履歴を含めています。今後の研究実装を進めたら、変更した機能ごとにコミットしてください。GitHubのブラウザ画面へファイルを一括アップロードするだけではローカルのコミット履歴が維持されません。履歴を残すには、GitHubで空のリポジトリを作成した後、ローカルから `git remote add origin ...` と `git push -u origin main` を実行します。

## 9. 実験データとプライバシー

- 生動画や画像、ログに個人情報・顔・周囲の会話が入らないように撮影する。
- 生画像は既定でGit管理対象外。必要なサンプルのみ匿名化・縮小して管理する。
- Brickognizeへ送信する画像は外部サービスへ送られる。送信対象を切り出し画像に限定し、不要な背景や個人情報を含めない。
- 実験データは元ファイルを上書きせず、試行IDで管理する。
