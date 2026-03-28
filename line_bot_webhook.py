import os
from pathlib import Path
import re
import unicodedata
from datetime import datetime
from dateutil.relativedelta import relativedelta  # pip install python-dateutil

import pandas as pd
from flask import Flask, request, abort

from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi,
    ReplyMessageRequest, TextMessage,
)
from linebot.v3.webhooks import (
    MessageEvent, TextMessageContent,
)

# ===== 設定 =====
CHANNEL_ACCESS_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
CHANNEL_SECRET = os.environ["LINE_CHANNEL_SECRET"]

EXCEL_PATH = Path(os.environ.get("RESERVATION_EXCEL_PATH", "reservation.xlsx"))

SHOP_NAME = "三好サービス"
STAFF_NAME = "三好"
TEL = "0574-43-0556"

# ===== 初期化 =====
app = Flask(__name__)
configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)


# ===== 共通：正規化 =====
def normalize(text: str) -> str:
    """全角→半角、英字小文字化、記号・スペース除去などで表記ゆれを吸収."""
    if text is None:
        return ""
    # 全角英数・記号などを半角へ
    t = unicodedata.normalize("NFKC", str(text))
    # 英字をすべて小文字に揃える
    t = t.lower()
    # 中黒・ハイフン系の記号を削除
    t = re.sub(r"[・･\-ー―‐‑─━]", "", t)
    # 全角・半角スペースや改行などの空白をすべて削除
    t = re.sub(r"\s+", "", t)
    return t


# ===== 顧客データ 読み書き =====
def load_customers() -> pd.DataFrame:
    df = pd.read_excel(EXCEL_PATH)

    # 必要な列が無ければ追加
    if "line_user_id" not in df.columns:
        df["line_user_id"] = ""

    # 内部用キー（car_no の正規化）を作成
    df["car_no_key"] = df["car_no"].astype(str).apply(normalize)

    return df


def save_customers(df: pd.DataFrame) -> None:
    df.to_excel(EXCEL_PATH, index=False)


# ===== Webhook エンドポイント =====
@app.route("/callback", methods=["POST"])
def callback():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        app.logger.info("Invalid signature")
        abort(400)

    return "OK"


# ===== 「ナンバーだけ」で line_user_id を紐づけ =====
@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event: MessageEvent):
    user_id = event.source.user_id
    text = event.message.text.strip()

    # 期待するフォーマット: 例) "岐阜583け8867" や "岐阜 583 け 8867"
    car_no_input = text
    car_no_key = normalize(car_no_input)

    if not car_no_key:
        reply_text = (
            "車両情報とLINEを連携するために、\n"
            "「岐阜5XXけ1XXX」のように、\n"
            "【ナンバーだけ】送ってください。"
        )
        reply_message(event.reply_token, reply_text)
        return

    df = load_customers()
    mask = df["car_no_key"] == car_no_key

    if mask.sum() == 1:
        # 1件だけヒット → line_user_id を保存
        df.loc[mask, "line_user_id"] = user_id
        save_customers(df)

        row = df.loc[mask].iloc[0]
        disp_name = row["name"]
        disp_car = row["car_no"]

        # ここで「2年後の日付」を計算
        today = datetime.today()
        two_years_later = today + relativedelta(years=2)
        expire_str = two_years_later.strftime("%Y年%m月%d日")

        reply_text = (
            f"{disp_name} 様（{disp_car}）ですね。\n"
            "お客様情報とLINEの連携が完了しました！\n"
            "今後は予約のリマインドや車検のご案内を、こちらのLINEにお届けします。\n"
            "\n"
            "【紹介キャンペーン 車検5,000円OFFクーポン】\n"
            f"有効期限：{expire_str} まで（発行日から2年間・お一人様1回限り）\n"
            "ご利用の際はこのトーク画面をスタッフにお見せください。\n"
            "\n"
            "予約のご連絡や個別のご相談はこちらからお願いいたします。\n"
            "https://lin.ee/nFdGQPjz"
        )

    elif mask.sum() == 0:
        reply_text = (
            "すみません、こちらで情報が見つかりませんでした。\n"
            "「岐阜5XXけ1XXX」のように、\n"
            "【ナンバーだけ】を、全角・半角やスペース、「・」「-」の有無は気にせず送ってください。"
        )
    else:
        reply_text = (
            "同じナンバーの情報が複数ありました。\n"
            "お手数ですが、お名前も含めてメッセージを送っていただくか、\n"
            f"お電話でご確認いただけますでしょうか。\n"
            f"お電話：{TEL}"
        )

    reply_message(event.reply_token, reply_text)


def reply_message(reply_token: str, text: str):
    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)
        req = ReplyMessageRequest(
            reply_token=reply_token,
            messages=[TextMessage(text=text)]
        )
        api.reply_message(req)


if __name__ == "__main__":
    # 常時起動しておくWebhookサーバー
    app.run(host="0.0.0.0", port=int(os.environ.get("WEBHOOK_PORT", "8000")))
