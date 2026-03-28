# line_bot

LINE Bot webhook とリマインドバッチを Raspberry Pi 上で動かすための構成です。

## 必要な環境変数

`.env.example` をコピーして `.env` を作成し、少なくとも以下を設定します。

- `LINE_CHANNEL_ACCESS_TOKEN`
- `LINE_CHANNEL_SECRET`
- `RESERVATION_EXCEL_PATH`
- `JSON_DIR`
- `WEBHOOK_PORT`

例:

```env
LINE_CHANNEL_ACCESS_TOKEN=...
LINE_CHANNEL_SECRET=...
RESERVATION_EXCEL_PATH=/home/pi/line_bot/data/reservation.xlsx
JSON_DIR=/home/pi/line_bot/data/json_backup
WEBHOOK_PORT=8000
```

## Raspberry Pi セットアップ

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
cd /home/pi
git clone https://github.com/tkgorira/line_bot.git
cd line_bot
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
mkdir -p /home/pi/line_bot/data/json_backup
```

`.env` を実値に書き換えたあと、Webhook を手動起動する場合:

```bash
set -a
source .env
set +a
.venv/bin/python line_bot_webhook.py
```

## systemd で常駐化

```bash
sudo cp deploy/systemd/line-bot-webhook.service /etc/systemd/system/
sudo cp deploy/systemd/line-bot-batch-60days.service /etc/systemd/system/
sudo cp deploy/systemd/line-bot-batch-60days.timer /etc/systemd/system/
sudo cp deploy/systemd/line-bot-batch-7days.service /etc/systemd/system/
sudo cp deploy/systemd/line-bot-batch-7days.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now line-bot-webhook.service
sudo systemctl enable --now line-bot-batch-60days.timer
sudo systemctl enable --now line-bot-batch-7days.timer
```

状態確認:

```bash
systemctl status line-bot-webhook.service
systemctl list-timers --all | grep line-bot
journalctl -u line-bot-webhook.service -f
```

## ngrok

```bash
mkdir -p /home/pi/.config/ngrok
cp deploy/ngrok/ngrok.yml.example /home/pi/.config/ngrok/ngrok.yml
```

`/home/pi/.config/ngrok/ngrok.yml` の `authtoken` を設定してから起動します。

```bash
ngrok start --all --config /home/pi/.config/ngrok/ngrok.yml
```

発行された HTTPS URL に `/callback` を付けて、LINE Developers の Webhook URL に設定します。

例:

```text
https://xxxxxxxx.ngrok-free.app/callback
```

## 注意

- `reserve_input_app.py` は Tkinter GUI です。Raspberry Pi をサーバー用途で使う場合は通常は起動不要です。