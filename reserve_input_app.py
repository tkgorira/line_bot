from pathlib import Path
import os
import tempfile
import unicodedata
from datetime import datetime, date

import pandas as pd
import tkinter as tk
from tkinter import ttk, messagebox

# 読み込む予約台帳のパス
EXCEL_PATH = Path(os.environ.get("RESERVATION_EXCEL_PATH", "reservation.xlsx"))


def extract_last4_digits(car_no: str) -> str:
    """car_no から数字だけ取り出して末尾4桁を返す（全角→半角を正規化）"""
    s = unicodedata.normalize("NFKC", str(car_no))
    digits = "".join(ch for ch in s if ch.isdigit())
    if len(digits) <= 4:
        return digits
    return digits[-4:]


class ReserveApp:
    def __init__(self, root):
        self.root = root
        self.root.title("車検予約フォーム")

        # ---- データ読み込み ----
        try:
            self.df = pd.read_excel(EXCEL_PATH, dtype={"car_no": "string"})
        except Exception as e:
            messagebox.showerror("エラー", f"予約台帳の読み込みに失敗しました。\n{e}")
            self.root.destroy()
            return

        # last4 列を作成
        self.df["last4"] = self.df["car_no"].apply(extract_last4_digits)

        # ---- Notebook（タブ） ----
        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True)

        self.frame_input = ttk.Frame(notebook)
        self.frame_list = ttk.Frame(notebook)

        notebook.add(self.frame_input, text="予約入力")
        notebook.add(self.frame_list, text="予約一覧")

        # =========================
        # 予約入力タブ UI
        # =========================
        self.search_result = self.df.iloc[0:0].copy()

        frm_top = ttk.Frame(self.frame_input)
        frm_top.pack(padx=10, pady=10, fill="x")

        ttk.Label(frm_top, text="ナンバー下4桁:").grid(row=0, column=0, sticky="w")
        self.entry_last4 = ttk.Entry(frm_top, width=10)
        self.entry_last4.grid(row=0, column=1, sticky="w", padx=(5, 10))

        btn_search = ttk.Button(frm_top, text="検索", command=self.search)
        btn_search.grid(row=0, column=2, sticky="w")

        # 検索結果 Treeview
        columns = ("name", "car_no", "reserve_date")
        self.tree = ttk.Treeview(self.frame_input, columns=columns, show="headings", height=8)
        self.tree.pack(padx=10, pady=10, fill="both", expand=True)

        self.tree.heading("name", text="名前")
        self.tree.heading("car_no", text="ナンバー")
        self.tree.heading("reserve_date", text="予約日")

        self.tree.column("name", width=150)
        self.tree.column("car_no", width=150)
        self.tree.column("reserve_date", width=120)

        # 予約日入力
        frm_bottom = ttk.Frame(self.frame_input)
        frm_bottom.pack(padx=10, pady=10, fill="x")

        ttk.Label(frm_bottom, text="予約日(YYYY-MM-DD):").grid(row=0, column=0, sticky="w")
        self.entry_date = ttk.Entry(frm_bottom, width=15)
        self.entry_date.grid(row=0, column=1, sticky="w", padx=(5, 10))

        btn_set = ttk.Button(frm_bottom, text="予約日を登録", command=self.set_reserve_date)
        btn_set.grid(row=0, column=2, sticky="w")

        # =========================
        # 予約一覧タブ UI
        # =========================
        frm_ctrl = ttk.Frame(self.frame_list)
        frm_ctrl.pack(padx=10, pady=(10, 0), fill="x")

        btn_reload = ttk.Button(frm_ctrl, text="最新の予約を読み込み", command=self.reload_reserved)
        btn_reload.pack(anchor="w")

        cols = ("name", "car_no", "reserve_date")
        self.tree_reserved = ttk.Treeview(self.frame_list, columns=cols, show="headings", height=12)
        self.tree_reserved.pack(padx=10, pady=10, fill="both", expand=True)

        self.tree_reserved.heading("name", text="名前")
        self.tree_reserved.heading("car_no", text="ナンバー")
        self.tree_reserved.heading("reserve_date", text="予約日")

        self.tree_reserved.column("name", width=150)
        self.tree_reserved.column("car_no", width=150)
        self.tree_reserved.column("reserve_date", width=120)

        # 起動時に一度読み込む
        self.reload_reserved()

    # ---- 予約入力タブ: 検索処理 ----
    def search(self):
        raw = self.entry_last4.get().strip()
        last4 = extract_last4_digits(raw) if raw else ""

        if raw and (not last4 or len(last4) != 4):
            messagebox.showwarning("入力エラー", "ナンバー下4桁を4桁で入力してください。")
            return

        if last4:
            hit_df = self.df[self.df["last4"] == last4].copy()
        else:
            hit_df = self.df.copy()

        # Treeview をクリア
        for item in self.tree.get_children():
            self.tree.delete(item)

        if hit_df.empty:
            messagebox.showinfo("検索結果", "該当する車両が見つかりませんでした。")
            self.search_result = self.df.iloc[0:0].copy()
            return

        self.search_result = hit_df.reset_index()

        for i, row in self.search_result.iterrows():
            reserve_str = ""
            val = row.get("reserve_date")
            if pd.notna(val):
                if isinstance(val, (datetime, date)):
                    reserve_str = val.strftime("%Y-%m-%d")
                else:
                    reserve_str = str(val)

            self.tree.insert(
                "",
                "end",
                iid=str(i),
                values=(row.get("name", ""), row.get("car_no", ""), reserve_str),
            )

    # ---- 予約入力タブ: 予約日登録処理 ----
    def set_reserve_date(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("選択エラー", "予約日を登録する車両を選択してください。")
            return

        item_id = sel[0]
        row_idx = int(item_id)
        row = self.search_result.loc[row_idx]

        date_str = self.entry_date.get().strip()
        if not date_str:
            messagebox.showwarning("入力エラー", "予約日を入力してください。")
            return

        try:
            reserve_dt = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showerror("入力エラー", "予約日は YYYY-MM-DD 形式で入力してください。")
            return

        if reserve_dt < date.today():
            messagebox.showerror("入力エラー", "過去の日付は登録できません。")
            return

        old_val = row.get("reserve_date")
        if pd.notna(old_val):
            if isinstance(old_val, (datetime, date)):
                old_str = old_val.strftime("%Y-%m-%d")
            else:
                old_str = str(old_val)

            ans = messagebox.askyesno(
                "確認",
                f"既に予約日 {old_str} が登録されています。\n"
                f"{date_str} で上書きしてよろしいですか？",
            )
            if not ans:
                return

        orig_idx = row["index"]
        # dtype 互換のため Timestamp で代入[web:24][web:28]
        self.df.at[orig_idx, "reserve_date"] = pd.Timestamp(reserve_dt)

        # Excel に保存（tmp に書いてから置き換え）[web:28][web:31]
        try:
            out_df = self.df.drop(columns=["last4"], inplace=False)

            dir_path = EXCEL_PATH.parent
            fd, tmp_path = tempfile.mkstemp(dir=str(dir_path), suffix=".xlsx")
            os.close(fd)

            out_df.to_excel(tmp_path, index=False)
            os.replace(tmp_path, EXCEL_PATH)

        except Exception as e:
            messagebox.showerror("保存エラー", f"予約台帳の保存に失敗しました。\n{e}")
            return

        messagebox.showinfo("完了", "予約日を登録しました。")

        # 再検索＆予約一覧も更新
        self.search()
        self.reload_reserved()

    # ---- 予約一覧タブ: 再読み込み ----
    def reload_reserved(self):
        """reserve_date が入っている行だけを予約一覧タブに表示"""
        try:
            # 一覧は常にファイル最新を見に行く
            self.df = pd.read_excel(EXCEL_PATH, dtype={"car_no": "string"})
        except Exception as e:
            messagebox.showerror("エラー", f"予約台帳の再読み込みに失敗しました。\n{e}")
            return

        # last4 を再計算（入力タブ側も同じ df を使う）
        self.df["last4"] = self.df["car_no"].apply(extract_last4_digits)

        for item in self.tree_reserved.get_children():
            self.tree_reserved.delete(item)

        df_reserved = self.df[self.df["reserve_date"].notna()].copy()  # [web:42]

        if df_reserved.empty:
            return

        for _, row in df_reserved.iterrows():
            val = row.get("reserve_date")
            if isinstance(val, (datetime, date)):
                reserve_str = val.strftime("%Y-%m-%d")
            else:
                reserve_str = str(val) if pd.notna(val) else ""

            self.tree_reserved.insert(
                "",
                "end",
                values=(row.get("name", ""), row.get("car_no", ""), reserve_str),
            )


def main():
    root = tk.Tk()
    app = ReserveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
