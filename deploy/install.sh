#!/bin/sh
# 首次安装。只监听服务器环回地址，不改动现有站点。
set -eu
cd "$(dirname "$0")/.."
if [ -e /etc/systemd/system/singroom.service ] || [ -e /opt/singroom ]; then
    echo "已存在 SingRoom，请按升级步骤操作" >&2
    exit 1
fi
getent passwd singroom >/dev/null || adduser --system --group --home /var/lib/singroom --no-create-home singroom
install -d -m 755 /opt/singroom
cp -r server web VERSION requirements.txt /opt/singroom/
python3 -m venv /opt/singroom/.venv
/opt/singroom/.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
install -m 644 deploy/singroom.service /etc/systemd/system/singroom.service
systemctl daemon-reload
systemctl enable --now singroom.service
