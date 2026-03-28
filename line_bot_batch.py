import os
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi,
    PushMessageRequest, TextMessage,
)

# ===== 設定 =====
CHANNEL_ACCESS_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]

EXCEL_PATH = Path(os.environ.get("RESERVATION_EXCEL_PATH", "reservation.xlsx"))

SHOP_NAME = "三好サービス株式会社"
STAFF_NAME = "三好"
TEL = "0574-43-0556"

# トーク用アカウント（お客さんがやり取りする方）
TALK_ACCOUNT_URL = "https://lin.ee/tozkIT9"

configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)


def load_customers() -> pd.DataFrame:
    df = pd.read_excel(EXCEL_PATH)

    # 列名は reservation.xlsx の構成に合わせる
    # A: name, B: car_no, C: shaken_date, D: maker, E: model, F: reserve_date, G: line_user_id
    if "line_user_id" not in df.columns:
        df["line_user_id"] = ""

    df["name"] = df["name"].astype(str).str.strip()
    df["car_no"] = df["car_no"].astype(str).str.strip()

    # 日付に変換
    df["shaken_date"] = pd.to_datetime(df["shaken_date"])

    return df


def filter_shaken_60days_before(df: pd.DataFrame) -> pd.DataFrame:
    """今日から見て車検満了日が60日後の車だけ抽出."""
    today = datetime.today().date()
    target_date = today + timedelta(days=60)
    return df[df["shaken_date"].dt.date == target_date]


def build_shaken_message(row) -> str:
    name = row["name"]
    car_no = row["car_no"]
    maker = row.get("maker", "")
    shaken_date_str = row["shaken_date"].strftime("%Y年%m月%d日")

    # 「car_no, maker のお車」という表現に変更（型式は使わない）
    car_info = f"{car_no}, {maker} のお車"

    lines = [
        f"{name} 様",
        "",
        f"{SHOP_NAME}の{STAFF_NAME}です。",
        "",
        f"{car_info} の車検満了日が {shaken_date_str} となっております。",
        "そろそろ車検のご予約時期ですので、ご案内させていただきました。",
        "",
        "ご予約やご相談は、下記のトーク専用LINEアカウント、",
        "またはお電話にてお気軽にご連絡ください。",
        "",
        f"トーク専用LINE：{TALK_ACCOUNT_URL}",
        f"お電話：{TEL}",
    ]
    return "\n".join(lines)


def send_shaken_notice():
    df = load_customers()
    target_df = filter_shaken_60days_before(df)

    if target_df.empty:
        return

    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)

        for _, row in target_df.iterrows():
            user_id = row.get("line_user_id", "")
            if not user_id:
                # LINE未連携はスキップ
                continue

            text = build_shaken_message(row)

            req = PushMessageRequest(
                to=user_id,
                messages=[TextMessage(text=text)]
            )
            api.push_message(req)


if __name__ == "__main__":
    send_shaken_notice()
