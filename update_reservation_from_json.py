from pathlib import Path
import os
import json
import datetime as dt
import unicodedata
import re

import pandas as pd

# ===== 設定 =====
JSON_DIR = Path(os.environ.get("JSON_DIR", "json_backup"))
RESERVATION_XLSX = Path(os.environ.get("RESERVATION_EXCEL_PATH", str(JSON_DIR / "reservation.xlsx")))
# =================


def normalize_plate(raw: str) -> str:
    """
    reservation.xlsx の car_no_key と同じ方針で、
    ナンバーから全角・半角や空白の揺れを吸収して1本のキーにする。
    例: 「岐阜　４８０　ま　１４２２」→「岐阜480ま1422」
    """
    if raw is None:
        return ""
    t = unicodedata.normalize("NFKC", str(raw))
    t = re.sub(r"\s+", "", t)
    return t


def reiwa_to_date(cert) -> dt.date:
    """
    電子車検証の有効期間(令和)を西暦の date に変換。
    """
    y = int(str(cert.get("ValidPeriodExpirdateY", "1")).strip())  # 令和年
    m = int(str(cert.get("ValidPeriodExpirdateM", "1")).strip())
    d = int(str(cert.get("ValidPeriodExpirdateD", "1")).strip())
    return dt.date(2018 + y, m, d)  # 令和1年=2019年


def load_reservation() -> pd.DataFrame:
    """
    既存の reservation.xlsx を読み込む。
    無ければ空の DataFrame を既存と同じ列順で作る。
    """
    cols = [
        "name",
        "car_no",
        "shaken_date",
        "maker",
        "model",
        "reserve_date",
        "line_user_id",
        "car_no_key",
    ]

    if RESERVATION_XLSX.exists():
        df = pd.read_excel(RESERVATION_XLSX)
        # 必要な列が無ければ追加しておく
        for c in cols:
            if c not in df.columns:
                df[c] = "" if c not in ("reserve_date", "shaken_date") else pd.NaT
        df = df[cols]
    else:
        df = pd.DataFrame(columns=cols)

    # キーは文字列として扱う
    df["car_no_key"] = df["car_no_key"].astype(str)

    return df


def main():
    df = load_reservation()
    new_rows = []

    for fname in os.listdir(JSON_DIR):
        if not fname.lower().endswith(".json"):
            continue

        path = JSON_DIR / fname
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        cert = data.get("CertInfo", {})

        # 使用者名がマスク(＊＊＊)なら、所有者名を使う
        user_name = cert.get("UsernameLowLevelChar", "")
        owner_name = cert.get("OwnernameLowLevelChar", "")
        name = user_name if user_name and "＊" not in user_name else owner_name

        car_no = cert.get("EntryNoCarNo", "")
        maker = cert.get("CarName", "")
        model = cert.get("Model", "")

        car_no_key = normalize_plate(car_no)
        shaken_date = reiwa_to_date(cert)

        # 同じ car_no_key の既存行を一旦削除
        df = df[df["car_no_key"] != car_no_key]

        new_rows.append({
            "name": name,
            "car_no": car_no,
            "shaken_date": shaken_date,
            "maker": maker,
            "model": model,
            "reserve_date": pd.NaT,  # 予約日はまだ未定
            "line_user_id": "",      # 紐づけ前
            "car_no_key": car_no_key,
        })

    if not new_rows:
        print("追加対象はありません。")
        return

    # 新規行を結合
    df = pd.concat([df, pd.DataFrame(new_rows)], ignore_index=True)

    # shaken_date を datetime64[ns] に統一（date と Timestamp が混ざるエラー対策）[web:123][web:131]
    df["shaken_date"] = pd.to_datetime(df["shaken_date"])

    # car_no_key が重複していたら「車検日が新しい行だけ」残す
    df = df.sort_values("shaken_date").drop_duplicates(
        subset=["car_no_key"], keep="last"
    )  # [web:93][web:99]

    # 既存と同じ列順で保存
    df.to_excel(RESERVATION_XLSX, index=False)
    print(f"{len(new_rows)} 件更新（新規＋上書き）しました。")


if __name__ == "__main__":
    main()
