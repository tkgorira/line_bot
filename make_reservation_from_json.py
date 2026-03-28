import os
import json
import re
import unicodedata
from pathlib import Path
import datetime as dt

import pandas as pd

# ===== 設定 =====
JSON_DIR = Path(os.environ.get("JSON_DIR", "json_backup"))
RESERVE_XLSX = Path(os.environ.get("RESERVATION_EXCEL_PATH", str(JSON_DIR / "reservation.xlsx")))
# =================


def normalize(text: str) -> str:
    """名前・ナンバーの表記ゆれをだいぶ吸収する正規化."""
    if text is None:
        return ""
    t = unicodedata.normalize("NFKC", str(text))
    t = re.sub(r"\s+", "", t)
    return t


def reiwa_to_gregorian(year_str: str) -> int:
    """令和n年 → 西暦."""
    n = int(year_str.strip())
    return 2018 + n  # 令和1年=2019年


def load_json_cars(json_dir: Path):
    """
    JSONフォルダから車情報を読み込み、reservation.xlsx の1行分になる dict のリストを返す。
    """
    rows = []

    for fname in os.listdir(json_dir):
        if not fname.lower().endswith(".json"):
            continue

        path = json_dir / fname
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        cert = data.get("CertInfo", {})

        # ---- 名前の決め方 ----
        # 1. 使用者名を見て、"＊" を含む（マスクされている）場合は使わない
        # 2. それ以外は所有者名を使う
        uname = (cert.get("UsernameLowLevelChar") or "").strip()
        owner = (cert.get("OwnernameLowLevelChar") or "").strip()

        if uname and "＊" not in uname:
            raw_name = uname
        else:
            raw_name = owner

        raw_no = cert.get("EntryNoCarNo", "")

        name_disp = str(raw_name).strip()
        car_no_disp = str(raw_no).strip()

        name_norm = normalize(raw_name)
        car_no_norm = normalize(raw_no)

        # 車検満了日（令和→西暦）
        y = reiwa_to_gregorian(cert.get("ValidPeriodExpirdateY", "0"))
        m = int(cert.get("ValidPeriodExpirdateM", "1").strip())
        d = int(cert.get("ValidPeriodExpirdateD", "1").strip())
        shaken_date = dt.date(y, m, d)

        maker = cert.get("CarName", "")
        model = cert.get("Model", "")

        rows.append({
            "name": name_disp,
            "car_no": car_no_disp,
            "shaken_date": shaken_date,
            "maker": maker,
            "model": model,
            # 予約日・LINE ID は後で入れる
            "reserve_date": pd.NaT,
            "line_user_id": "",
            # 内部用キー
            "name_key": name_norm,
            "car_no_key": car_no_norm,
        })

    return rows


def main():
    rows = load_json_cars(JSON_DIR)

    if not rows:
        print("JSONが見つかりませんでした。")
        return

    df = pd.DataFrame(rows)

    # 同じ name_key + car_no_key が複数あれば、車検満了日が新しい方を残すなど
    df.sort_values("shaken_date", inplace=True)
    df = df.drop_duplicates(subset=["name_key", "car_no_key"], keep="last")

    # 既存の reservation.xlsx があれば、予約日・line_user_id を引き継ぐ
    if RESERVE_XLSX.exists():
        old = pd.read_excel(RESERVE_XLSX)

        # キー列が無い場合に備えて作成
        if "name_key" not in old.columns:
            old["name_key"] = (
                old["name"]
                .astype(str)
                .str.replace(r"\s+", "", regex=True)
            )
        if "car_no_key" not in old.columns:
            old["car_no_key"] = (
                old["car_no"]
                .astype(str)
                .str.replace(r"\s+", "", regex=True)
            )

        # 無い列はここで作成
        if "reserve_date" not in old.columns:
            old["reserve_date"] = pd.NaT
        if "line_user_id" not in old.columns:
            old["line_user_id"] = ""

        merged = pd.merge(
            df,
            old[["name_key", "car_no_key", "reserve_date", "line_user_id"]],
            on=["name_key", "car_no_key"],
            how="left",
            suffixes=("", "_old"),
        )

        # 既存の予約日・line_user_id があれば優先
        merged["reserve_date"] = merged["reserve_date_old"].combine_first(merged["reserve_date"])
        merged["line_user_id"] = merged["line_user_id_old"].combine_first(merged["line_user_id"])

        df = merged.drop(columns=["reserve_date_old", "line_user_id_old"])

    # 表に見せたい列だけ残す
    df_out = df[["name", "car_no", "shaken_date", "maker", "model", "reserve_date", "line_user_id"]]

    # 既存ファイルを上書き保存（重複はここまでで整理済み）
    df_out.to_excel(RESERVE_XLSX, index=False)
    print(f"書き込み完了: {RESERVE_XLSX}")


if __name__ == "__main__":
    main()
