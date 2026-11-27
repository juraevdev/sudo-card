"""Setup HTTPS reverse proxy for Play release API."""
from __future__ import annotations

import os
import sys

import paramiko

HOST = "173.249.47.202"
DOMAIN = "173-249-47-202.sslip.io"
API_UPSTREAM = "127.0.0.1:18200"
NGINX_SITE = "/etc/nginx/sites-available/mid-ecard"
NGINX_LINK = "/etc/nginx/sites-enabled/mid-ecard"


def main() -> int:
    pw = os.environ.get("DEPLOY_SSH_PASSWORD")
    if not pw:
        print("DEPLOY_SSH_PASSWORD missing", file=sys.stderr)
        return 2

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, username="root", password=pw, timeout=30, allow_agent=False, look_for_keys=False)

    def run(cmd: str, timeout: int = 300) -> tuple[int, str]:
        print(">>", cmd)
        _, o, e = ssh.exec_command(cmd, get_pty=True, timeout=timeout)
        out = (o.read() + e.read()).decode(errors="replace")
        code = o.channel.recv_exit_status()
        print(out[-4000:])
        print("exit", code)
        return code, out

    run("ss -tlnp | grep -E ':80|:443|:8200|:18200' || true")
    run(
        "export DEBIAN_FRONTEND=noninteractive; "
        "apt-get update -y >/tmp/apt.out 2>&1; "
        "apt-get install -y nginx certbot python3-certbot-nginx >/tmp/apt-install.out 2>&1; "
        "tail -20 /tmp/apt-install.out; which nginx; which certbot"
    )

    # Keep existing :8200 HTTP proxy if present; add :80/:443 for Play HTTPS.
    conf = f"""
server {{
    listen 80;
    listen [::]:80;
    server_name {DOMAIN} {HOST};

    location /.well-known/acme-challenge/ {{
        root /var/www/html;
    }}

    location / {{
        proxy_pass http://{API_UPSTREAM};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        client_max_body_size 20m;
    }}
}}
""".strip()

    sftp = ssh.open_sftp()
    with sftp.file(NGINX_SITE, "w") as f:
        f.write(conf + "\n")
    sftp.close()

    run(f"ln -sfn {NGINX_SITE} {NGINX_LINK}")
    run("mkdir -p /var/www/html; nginx -t && systemctl reload nginx")

    # Obtain certificate (HTTP-01). Non-interactive.
    code, _ = run(
        f"certbot --nginx -d {DOMAIN} --non-interactive --agree-tos "
        f"--register-unsafely-without-email --redirect "
        f"--preferred-challenges http"
    )
    if code != 0:
        # Fallback: certonly then install manually
        run(
            f"certbot certonly --webroot -w /var/www/html -d {DOMAIN} "
            f"--non-interactive --agree-tos --register-unsafely-without-email"
        )
        ssl_conf = f"""
server {{
    listen 80;
    listen [::]:80;
    server_name {DOMAIN} {HOST};
    location /.well-known/acme-challenge/ {{ root /var/www/html; }}
    location / {{ return 301 https://$host$request_uri; }}
}}

server {{
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name {DOMAIN};

    ssl_certificate /etc/letsencrypt/live/{DOMAIN}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{DOMAIN}/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    location / {{
        proxy_pass http://{API_UPSTREAM};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        client_max_body_size 20m;
    }}
}}
""".strip()
        sftp = ssh.open_sftp()
        with sftp.file(NGINX_SITE, "w") as f:
            f.write(ssl_conf + "\n")
        sftp.close()
        run("nginx -t && systemctl reload nginx")

    # Host privacy policy for Play Console URL
    privacy = """<!DOCTYPE html>
<html lang="uz"><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>MID E-Card / MID Scanner — Maxfiylik siyosati</title>
<style>body{font-family:system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 16px;line-height:1.5;color:#222}
h1{font-size:1.4rem}h2{font-size:1.1rem;margin-top:1.6rem}</style></head><body>
<h1>Maxfiylik siyosati</h1>
<p><strong>MID IT TEAM</strong> — MID E-Card va MID Scanner ilovalari.</p>
<h2>Qanday ma’lumotlar</h2>
<ul>
<li>Ism, a’zo/karta identifikatori, telefon (agar berilsa)</li>
<li>Kirish hodisalari (vaqt, joy, natija)</li>
<li>MID Scanner: yuz biometriya shabloni (kirish nazorati uchun)</li>
</ul>
<h2>Maqsad</h2>
<p>Tashkilot hududiga kirishni boshqarish, kartani faollashtirish va skaner orqali tasdiqlash.</p>
<h2>Saqlash</h2>
<p>Ma’lumotlar tashkilot serverida saqlanadi, reklama uchun uchinchi tomonga sotilmaydi.</p>
<h2>Rozilik va o‘chirish</h2>
<p>Biometrik ma’lumotlar uchun rozilik olinadi. O‘chirishni tashkilot administratori orqali so‘rash mumkin.</p>
<h2>Aloqa</h2>
<p>MID IT TEAM — support orqali murojaat qiling.</p>
<p>Yangilangan: 2026-11-27</p>
</body></html>
"""
    run("mkdir -p /var/www/mid-privacy")
    sftp = ssh.open_sftp()
    with sftp.file("/var/www/mid-privacy/index.html", "w") as f:
        f.write(privacy)
    # Ensure privacy is served
    # Append location if certbot rewrote site — write dedicated snippet
    with sftp.file("/etc/nginx/sites-available/mid-privacy", "w") as f:
        f.write(
            f"""
server {{
    listen 80;
    listen [::]:80;
    server_name privacy-{DOMAIN};
    root /var/www/mid-privacy;
    index index.html;
}}
""".strip()
            + "\n"
        )
    sftp.close()

    # Serve privacy on main domain path /privacy/
    run(
        "python3 - <<'PY'\n"
        "from pathlib import Path\n"
        f"p=Path('{NGINX_SITE}')\n"
        "t=p.read_text()\n"
        "block='''    location /privacy/ {\\n"
        "        alias /var/www/mid-privacy/;\\n"
        "        index index.html;\\n"
        "    }\\n'''\n"
        "if '/privacy/' not in t:\n"
        "    t=t.replace('location / {', block+'\\n    location / {', 1)\n"
        "    # also inside 443 server if present: replace only first occurrence each server via simple insert before every proxy location once\n"
        "    p.write_text(t)\n"
        "print('privacy path ok')\n"
        "PY"
    )
    # Simpler: always rewrite both HTTP and HTTPS servers with privacy location via full template if cert exists
    run(f"test -f /etc/letsencrypt/live/{DOMAIN}/fullchain.pem && echo HAS_CERT || echo NO_CERT")
    code, out = run(f"test -f /etc/letsencrypt/live/{DOMAIN}/fullchain.pem")
    if code == 0:
        final = f"""
server {{
    listen 80;
    listen [::]:80;
    server_name {DOMAIN} {HOST};
    location /.well-known/acme-challenge/ {{ root /var/www/html; }}
    location /privacy/ {{ alias /var/www/mid-privacy/; index index.html; }}
    location / {{ return 301 https://$host$request_uri; }}
}}

server {{
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name {DOMAIN};

    ssl_certificate /etc/letsencrypt/live/{DOMAIN}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{DOMAIN}/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    location /privacy/ {{
        alias /var/www/mid-privacy/;
        index index.html;
    }}

    location / {{
        proxy_pass http://{API_UPSTREAM};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
        client_max_body_size 20m;
    }}
}}
""".strip()
        sftp = ssh.open_sftp()
        with sftp.file(NGINX_SITE, "w") as f:
            f.write(final + "\n")
        sftp.close()
        run("nginx -t && systemctl reload nginx")

    run(f"curl -fsS https://{DOMAIN}/health || true")
    run(f"curl -fsS https://{DOMAIN}/privacy/ || true")
    # Keep :8200 working for old APKs
    run("curl -fsS http://127.0.0.1:8200/health || curl -fsS http://127.0.0.1:18200/health || true")
    ssh.close()
    print("API_HTTPS=https://" + DOMAIN)
    print("PRIVACY=https://" + DOMAIN + "/privacy/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
