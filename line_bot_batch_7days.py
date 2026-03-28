import os
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
from linebot.v3.messaging import (
    Configuration, ApiClient, MessagingApi,
    PushMessageRequest, TextMessage,
)

CHANNEL_ACCESS_TOKEN = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]

EXCEL_PATH = Path(os.environ.get("RESERVATION_EXCEL_PATH", "reservation.xlsx"))

SHOP_NAME = "三好サービス"
STAFF_NAME = "三好"
TEL = "0574-43-0556"

configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)


def load_customers() -> pd.DataFrame:
    df = pd.read_excel(EXCEL_PATH)

    if "line_user_id" not in df.columns:
        df["line_user_id"] = ""

    df["name"] = df["name"].astype(str).str.strip()
    df["car_no"] = df["car_no"].astype(str).str.strip()
    df["maker"] = df["maker"].astype(str).str.strip()

    df["reserve_date"] = pd.to_datetime(df["reserve_date"])

    return df


def filter_reserve_7days_before(df: pd.DataFrame) -> pd.DataFrame:
    today = datetime.today().date()
    target_date = today + timedelta(days=7)
    return df[df["reserve_date"].dt.date == target_date]


def build_reserve_message(row) -> str:
    name = row["name"]
    car_no = row["car_no"]
    maker = row.get("maker", "")
    reserve_date_str = row["reserve_date"].strftime("%Y年%m月%d日")

    car_info = f"{car_no}, {maker} のお車"

    lines = [
        f"{name} 様",
        "",
        f"{SHOP_NAME}の{STAFF_NAME}です。",
        "",
        f"{reserve_date_str} に {car_info} の車検予約をいただいております。",
        "1週間後にご来店予定となりますので、日程のご確認をお願いいたします。",
        "",
        "ご変更やご不明点がございましたら、このトーク画面からお気軽にご連絡ください。",
        f"お電話：{TEL}",
    ]
    return "\n".join(lines)


def send_reserve_notice():
    df = load_customers()
    target_df = filter_reserve_7days_before(df)

    if target_df.empty:
        return

    with ApiClient(configuration) as api_client:
        api = MessagingApi(api_client)

        for _, row in target_df.iterrows():
            user_id = row.get("line_user_id", "")
            if not user_id:
                continue

            text = build_reserve_message(row)

            req = PushMessageRequest(
                to=user_id,
                messages=[TextMessage(text=text)]
            )
            api.push_message(req)


if __name__ == "__main__":
    send_reserve_notice()
