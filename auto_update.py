#!/usr/bin/env python3
import sys
import os
import time
import argparse
import subprocess
import json
import re
import csv
import sqlite3
import datetime
import urllib.request
from bs4 import BeautifulSoup
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "vietlott_535.db")
CSV_PATH = os.path.join(BASE_DIR, "vietlott_535.csv")
JSON_PATH = os.path.join(BASE_DIR, "vietlott_535.json")
LOG_PATH = os.path.join(BASE_DIR, "auto_update.log")

DETAIL_RESULT_URL = "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/535?id={draw_code}&nocatche=1"
BACKUP_XOSOMINHNGOC_URL = "https://xosominhngoc.net.vn/kqxs-lotto-535"
BACKUP_KETQUADIENTOAN_URL = "https://www.ketquadientoan.com/ket-qua-xo-so-dien-toan-lotto-535.html"
BACKUP_XSMN_URL = "https://xsmn.mobi/xs-lotto-5-35.html"
HTTP_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
}
MAX_DETAIL_LOOKAHEAD = 100
MAX_LISTING_PAGES = 11

def log(msg):
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    formatted = f"[{now}] {msg}"
    print(formatted)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(formatted + "\n")
    except Exception:
        pass

def report_github_action_error(message):
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    escaped = str(message).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::error title=Official results unavailable::{escaped}")


def get_session_and_key():
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    url = "https://vietlott.vn/vi/trung-thuong/ket-qua-trung-thuong/winning-number-535"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    html = opener.open(req, timeout=15).read().decode("utf-8")
    
    key_match = re.search(r"ServerSideDrawResult\(RenderInfo,\s*[\x27\"]([^\x27\"]+)[\x27\"]", html)
    if not key_match:
        raise ValueError("Could not find Key in page HTML")
    key = key_match.group(1)
    
    render_req = urllib.request.Request(
        "https://vietlott.vn/ajaxpro/Vietlott.Utility.WebEnvironments,Vietlott.Utility.ashx",
        data=json.dumps({"SiteId": "main.frontend.vi"}).encode("utf-8"),
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Content-Type": "text/plain; charset=utf-8",
            "X-AjaxPro-Method": "ServerSideFrontEndCreateRenderInfo"
        }
    )
    render_info = json.loads(opener.open(render_req, timeout=15).read().decode("utf-8"))["value"]
    render_info["SiteLang"] = "vi"
    return opener, key, render_info

def fetch_page_draws(opener, key, render_info, arr_numbers, page_idx):
    payload = {
        "ORenderInfo": render_info,
        "Key": key,
        "GameDrawId": "",
        "ArrayNumbers": arr_numbers,
        "CheckMulti": False,
        "PageIndex": page_idx
    }
    req = urllib.request.Request(
        "https://vietlott.vn/ajaxpro/Vietlott.PlugIn.WebParts.Game535CompareWebPart,Vietlott.PlugIn.WebParts.ashx",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Content-Type": "text/plain; charset=utf-8",
            "X-AjaxPro-Method": "ServerSideDrawResult"
        }
    )
    raw = opener.open(req, timeout=20).read().decode("utf-8")
    data = json.loads(raw)["value"]
    soup = BeautifulSoup(data.get("HtmlContent", ""), "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) >= 3:
            date_str = tds[0].get_text(strip=True)
            draw_str = tds[1].get_text(strip=True)
            spans = tds[2].find_all("span", class_="bong_tron")
            nums = [s.get_text(strip=True) for s in spans]
            if len(nums) == 6:
                rows.append({
                    "draw_id": int(draw_str),
                    "draw_code": draw_str,
                    "date": date_str,
                    "num1": int(nums[0]),
                    "num2": int(nums[1]),
                    "num3": int(nums[2]),
                    "num4": int(nums[3]),
                    "num5": int(nums[4]),
                    "special": int(nums[5]),
                    "numbers_str": f"{nums[0]} {nums[1]} {nums[2]} {nums[3]} {nums[4]} | {nums[5]}"
                })
    return rows

def parse_detail_draw_page(html, expected_draw_id):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one(".chitietketqua_title h5")
    if title is None:
        if "Không tìm thấy kết quả" in soup.get_text(" ", strip=True):
            return None
        raise ValueError("Official detail page does not contain a draw result")

    match = re.search(
        r"#\s*(\d+)\s+ngày\s+(\d{2}/\d{2}/\d{4})",
        title.get_text(" ", strip=True),
    )
    if not match:
        raise ValueError("Could not parse draw code and date from official detail page")

    draw_id = int(match.group(1))
    if draw_id != expected_draw_id:
        raise ValueError(f"Official detail page returned #{draw_id:05d}, expected #{expected_draw_id:05d}")

    nums = [span.get_text(strip=True) for span in soup.select(".day_so_ket_qua_v2 .bong_tron")]
    if len(nums) != 6 or any(not re.fullmatch(r"\d{2}", num) for num in nums):
        raise ValueError(f"Official detail page has invalid balls for #{draw_id:05d}")

    return {
        "draw_id": draw_id,
        "draw_code": f"{draw_id:05d}",
        "date": match.group(2),
        "num1": int(nums[0]),
        "num2": int(nums[1]),
        "num3": int(nums[2]),
        "num4": int(nums[3]),
        "num5": int(nums[4]),
        "special": int(nums[5]),
        "numbers_str": f"{nums[0]} {nums[1]} {nums[2]} {nums[3]} {nums[4]} | {nums[5]}",
    }

def fetch_draw_detail(opener, draw_id):
    url = DETAIL_RESULT_URL.format(draw_code=f"{draw_id:05d}")
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    html = opener.open(req, timeout=20).read().decode("utf-8")
    return parse_detail_draw_page(html, draw_id)

def fetch_new_draws_from_detail_pages(local_max):
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    new_draws = []
    for draw_id in range(local_max + 1, local_max + MAX_DETAIL_LOOKAHEAD + 1):
        draw = fetch_draw_detail(opener, draw_id)
        if draw is None:
            return new_draws
        new_draws.append(draw)
    raise RuntimeError(f"More than {MAX_DETAIL_LOOKAHEAD} new draws require a full resync")

def _build_validated_draw(draw_id, date_str, raw_balls, source_label):
    if not isinstance(draw_id, int) or draw_id < 1:
        raise ValueError(f"{source_label}: invalid draw_id {draw_id!r}")
    try:
        datetime.datetime.strptime(date_str, "%d/%m/%Y")
    except ValueError as exc:
        raise ValueError(f"{source_label}: invalid date {date_str!r} for #{draw_id:05d}") from exc
    if len(raw_balls) != 6 or any(not re.fullmatch(r"\d{1,2}", str(b).strip()) for b in raw_balls):
        raise ValueError(f"{source_label}: invalid ball tokens for #{draw_id:05d}")
    mains = [int(str(b).strip()) for b in raw_balls[:5]]
    special = int(str(raw_balls[5]).strip())
    if len(set(mains)) != 5 or any(not 1 <= x <= 35 for x in mains):
        raise ValueError(f"{source_label}: invalid main balls {mains} for #{draw_id:05d}")
    if not 1 <= special <= 12:
        raise ValueError(f"{source_label}: invalid special ball {special} for #{draw_id:05d}")
    mains = sorted(mains)
    formatted = [f"{x:02d}" for x in mains]
    sp_str = f"{special:02d}"
    return {
        "draw_id": draw_id,
        "draw_code": f"{draw_id:05d}",
        "date": date_str,
        "num1": mains[0],
        "num2": mains[1],
        "num3": mains[2],
        "num4": mains[3],
        "num5": mains[4],
        "special": special,
        "numbers_str": f"{' '.join(formatted)} | {sp_str}",
    }


def _fetch_html(url, timeout=20):
    req = urllib.request.Request(url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_xosominhngoc_draws(html):
    soup = BeautifulSoup(html, "html.parser")
    by_id = {}

    for ky in soup.select("a.vk-kyve"):
        header = ky.find_parent("header")
        if not header or not header.parent:
            continue
        m_id = re.search(r"#\s*(\d+)", ky.get_text(" ", strip=True))
        m_dt = re.search(r"(\d{2}/\d{2}/\d{4})", header.get_text(" ", strip=True))
        balls = [li.get_text(strip=True) for li in header.parent.select("ul.vk-bong li")]
        if m_id and m_dt and len(balls) == 6:
            draw = _build_validated_draw(int(m_id.group(1)), m_dt.group(1), balls, "xosominhngoc")
            by_id.setdefault(draw["draw_id"], draw)

    for item in soup.select("a.vlitem"):
        m_id = re.search(r"#\s*(\d+)", item.get_text(" ", strip=True))
        m_dt = re.search(r"(\d{2}/\d{2}/\d{4})", item.get_text(" ", strip=True))
        balls = [sp.get_text(strip=True) for sp in item.select(".vlso .kq")]
        if m_id and m_dt and len(balls) == 6:
            draw = _build_validated_draw(int(m_id.group(1)), m_dt.group(1), balls, "xosominhngoc")
            by_id.setdefault(draw["draw_id"], draw)

    if not by_id:
        raise ValueError("xosominhngoc page did not contain any Lotto 5/35 draws")
    return sorted(by_id.values(), key=lambda x: x["draw_id"], reverse=True)


def parse_ketquadientoan_draws(html):
    soup = BeautifulSoup(html, "html.parser")
    by_id = {}
    for box in soup.select(".box_kqxs_lotto"):
        title = box.select_one(".title_tt")
        if not title:
            continue
        txt = title.get_text(" ", strip=True)
        m_id = re.search(r"#\s*(\d+)", txt)
        m_dt = re.search(r"(\d{2}/\d{2}/\d{4})", txt)
        balls = [sp.get_text(strip=True) for sp in box.select(".box_ketqua .ball")]
        if m_id and m_dt and len(balls) == 6:
            draw = _build_validated_draw(int(m_id.group(1)), m_dt.group(1), balls, "ketquadientoan")
            by_id.setdefault(draw["draw_id"], draw)
    if not by_id:
        raise ValueError("ketquadientoan page did not contain any Lotto 5/35 draws")
    return sorted(by_id.values(), key=lambda x: x["draw_id"], reverse=True)


def parse_xsmn_draws(html):
    soup = BeautifulSoup(html, "html.parser")
    by_id = {}
    for banner in soup.select(".lotto535-banner"):
        if not banner.parent:
            continue
        txt = banner.get_text(" ", strip=True)
        m_id = re.search(r"#\s*(\d+)", txt)
        m_dt = re.search(r"(\d{2}/\d{2}/\d{4})", txt)
        balls = [sp.get_text(strip=True) for sp in banner.parent.select(".lotto535-ball")]
        if m_id and m_dt and len(balls) == 6:
            draw = _build_validated_draw(int(m_id.group(1)), m_dt.group(1), balls, "xsmn.mobi")
            by_id.setdefault(draw["draw_id"], draw)
    if not by_id:
        raise ValueError("xsmn.mobi page did not contain any Lotto 5/35 draws")
    return sorted(by_id.values(), key=lambda x: x["draw_id"], reverse=True)


def select_contiguous_new_draws(rows, local_max, source_label):
    if not rows:
        raise ValueError(f"{source_label}: empty draw list")
    by_id = {d["draw_id"]: d for d in rows}
    latest_id = max(by_id)
    if latest_id <= local_max:
        return []
    expected_ids = list(range(local_max + 1, latest_id + 1))
    missing = [did for did in expected_ids if did not in by_id]
    if missing:
        raise ValueError(
            f"{source_label}: thiếu các kỳ trung gian {missing[:5]} "
            f"(cần liên tiếp từ #{local_max + 1:05d} đến #{latest_id:05d})"
        )
    return [by_id[did] for did in expected_ids]


def fetch_new_draws_from_backup_sources(local_max):
    sources = [
        ("xosominhngoc.net.vn", BACKUP_XOSOMINHNGOC_URL, parse_xosominhngoc_draws),
        ("ketquadientoan.com", BACKUP_KETQUADIENTOAN_URL, parse_ketquadientoan_draws),
        ("xsmn.mobi", BACKUP_XSMN_URL, parse_xsmn_draws),
    ]
    errors = []
    merged = {}
    successful_sources = []
    for name, url, parser in sources:
        try:
            html = _fetch_html(url)
            parsed = parser(html)
            for d in parsed:
                merged.setdefault(d["draw_id"], d)
            latest_seen = max(d["draw_id"] for d in parsed)
            successful_sources.append(f"{name}(#{latest_seen:05d})")
            new_draws = select_contiguous_new_draws(list(merged.values()), local_max, name)
            if new_draws:
                log(
                    f"[✓] Đã đồng bộ {len(new_draws)} kỳ mới từ nguồn dự phòng {name} "
                    f"(đọc được {len(parsed)} kỳ, mới nhất #{latest_seen:05d})."
                )
                return new_draws
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            log(f"[!] Nguồn dự phòng {name} chưa đủ/lỗi: {exc}")

    if successful_sources:
        try:
            new_draws = select_contiguous_new_draws(
                list(merged.values()), local_max, ", ".join(successful_sources)
            )
            log(
                f"[✓] Đã đối chiếu nguồn dự phòng ({', '.join(successful_sources)}): "
                f"chưa có kỳ mới hơn #{local_max:05d}."
            )
            return new_draws
        except Exception as exc:
            errors.append(str(exc))
    raise RuntimeError("; ".join(errors))


def fetch_new_draws_from_listing(opener, key, render_info, local_max):
    arr_numbers = [[""] * 35 for _ in range(5)]
    new_draws = []
    for page in range(MAX_LISTING_PAGES):
        page_rows = fetch_page_draws(opener, key, render_info, arr_numbers, page)
        if not page_rows:
            if page == 0:
                raise ValueError("Official listing page did not contain any draws")
            return new_draws
        for draw in page_rows:
            if draw["draw_id"] <= local_max:
                return new_draws
            new_draws.append(draw)
    raise RuntimeError(f"More than {MAX_LISTING_PAGES} result pages require a detail-page fallback")

def sync_exports(conn):
    cur = conn.cursor()
    cur.execute("SELECT draw_id, draw_code, date, num1, num2, num3, num4, num5, special, numbers_str FROM draws ORDER BY draw_id ASC")
    rows = cur.fetchall()
    
    draws_list = []
    for r in rows:
        draws_list.append({
            "draw_id": r[0],
            "draw_code": r[1],
            "date": r[2],
            "num1": r[3],
            "num2": r[4],
            "num3": r[5],
            "num4": r[6],
            "num5": r[7],
            "special": r[8],
            "numbers_str": r[9]
        })
        
    # Write CSV
    fieldnames = ["draw_id", "draw_code", "date", "num1", "num2", "num3", "num4", "num5", "special", "numbers_str"]
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(draws_list)
        
    # Write JSON
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(draws_list, f, ensure_ascii=False, indent=2)

def update_charts_and_stats():
    script_path = os.path.join(BASE_DIR, "standardize_and_plot.py")
    if os.path.exists(script_path):
        log("[*] Đang cập nhật biểu đồ và bảng chuẩn hóa thống kê...")
        ret = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        if ret.returncode == 0:
            log("[✓] Đã cập nhật thành công 4 biểu đồ trong charts/ và file standardized.csv!")
        else:
            log(f"[!] Cảnh báo khi cập nhật biểu đồ: {ret.stderr[:200]}")

def update_once():
    if not os.path.exists(DB_PATH):
        log("[!] Chưa có cơ sở dữ liệu vietlott_535.db. Đang chạy cào toàn bộ...")
        scrape_script = os.path.join(BASE_DIR, "scrape_vietlott_535.py")
        subprocess.run([sys.executable, scrape_script], check=True)
        update_charts_and_stats()
        return True

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    local_max = cur.execute("SELECT MAX(draw_id) FROM draws").fetchone()[0] or 0
    
    log(f"[*] Kiểm tra cập nhật... Kỳ hiện tại trong máy: #{local_max:05d}")
    try:
        opener, key, render_info = get_session_and_key()
        new_draws = fetch_new_draws_from_listing(opener, key, render_info, local_max)
    except Exception as primary_error:
        log(f"[!] Nguồn danh sách Vietlott không khả dụng: {primary_error}. Đang thử trang kết quả chi tiết...")
        try:
            new_draws = fetch_new_draws_from_detail_pages(local_max)
        except Exception as detail_error:
            log(f"[!] Trang chi tiết Vietlott không khả dụng: {detail_error}. Đang chuyển sang nguồn dự phòng (xosominhngoc / ketquadientoan / xsmn)...")
            try:
                new_draws = fetch_new_draws_from_backup_sources(local_max)
            except Exception as backup_error:
                log(f"[!] Không thể lấy dữ liệu từ mọi nguồn: {backup_error}")
                report_github_action_error(
                    "All Vietlott result sources unavailable. "
                    f"Listing error: {primary_error}; detail-page error: {detail_error}; "
                    f"backup sources error: {backup_error}"
                )
                conn.close()
                return False

    if not new_draws:
        log(f"[-] Dữ liệu đã là mới nhất (Kỳ #{local_max:05d}). Không có kỳ mới.")
        conn.close()
        publish_data_updates()
        return None
    log(f"[+] Phát hiện {len(new_draws)} kỳ quay mới trên Vietlott!")
    sorted_new = sorted(new_draws, key=lambda x: x["draw_id"])
    for d in sorted_new:
        log(f"    + Thêm kỳ #{d['draw_code']} ({d['date']}): {d['numbers_str']}")
        cur.execute("INSERT OR REPLACE INTO draws VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
            d["draw_id"], d["draw_code"], d["date"],
            d["num1"], d["num2"], d["num3"], d["num4"], d["num5"],
            d["special"], d["numbers_str"]
        ))
        
    conn.commit()
    new_max, total_cnt = cur.execute("SELECT MAX(draw_id), count(*) FROM draws").fetchone()
    
    # Sync CSV and JSON
    sync_exports(conn)
    conn.close()
    log(f"[✓] Đã lưu vào database, CSV và JSON! Tổng cộng hiện có: {total_cnt} kỳ (Kỳ mới nhất: #{new_max:05d})")
    
    # Refresh charts & standardized data
    update_charts_and_stats()
    
    # Refresh static web app files (index.html & docs/index.html)
    gen_script = os.path.join(BASE_DIR, "generate_web_app.py")
    # GitHub Actions has a dedicated build step, including the no-new-draw path.
    if os.environ.get("GITHUB_ACTIONS") != "true" and os.path.exists(gen_script):
        subprocess.run([sys.executable, gen_script], cwd=BASE_DIR, check=True)
        log("[✓] Đã tạo lại index.html và docs/index.html cho Web App!")

    # Publish updates to GitHub Pages
    publish_data_updates(f"chore(auto-update): cập nhật kỳ #{new_max:05d} ({total_cnt} kỳ)")
    return True

DATA_TARGET_FILES = [
    "vietlott_535.db",
    "vietlott_535.json",
    "vietlott_535.csv",
    "vietlott_535_frequency_stats.csv",
    "vietlott_535_standardized.csv",
    "charts/01_frequency_distribution.png",
    "charts/02_zscore_standardized_balls.png",
    "charts/03_sum_histogram.png",
    "charts/04_special_numbers.png",
    "reports/top10_duel_1084.json",
    "index.html",
    "docs/index.html"
]

def publish_data_updates(commit_msg=None):
    """Chỉ commit và push các file dữ liệu được chỉ định; cô lập hoàn toàn các file đang stage của người dùng."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return
    git_dir = os.path.join(BASE_DIR, ".git")
    if not os.path.exists(git_dir):
        return

    try:
        existing = [f for f in DATA_TARGET_FILES if os.path.exists(os.path.join(BASE_DIR, f))]
        if existing:
            subprocess.run(["git", "add", "--"] + existing, cwd=BASE_DIR, capture_output=True)

        # Chỉ commit những file thuộc DATA_TARGET_FILES có thay đổi staged
        staged_targets = subprocess.run(
            ["git", "diff", "--staged", "--name-only", "--"] + existing,
            cwd=BASE_DIR, capture_output=True, text=True
        ).stdout.splitlines()

        if staged_targets:
            msg = commit_msg or "chore(auto-update): cập nhật dữ liệu kỳ quay mới"
            subprocess.run(["git", "commit", "-m", msg, "--"] + staged_targets, cwd=BASE_DIR, capture_output=True, text=True)

        # Kiểm tra và đẩy commit tồn đọng lên GitHub
        status_res = subprocess.run(["git", "status", "-sb"], cwd=BASE_DIR, capture_output=True, text=True)
        if "ahead" in status_res.stdout:
            p_res = subprocess.run(["git", "push", "origin", "main"], cwd=BASE_DIR, capture_output=True, text=True)
            if p_res.returncode == 0:
                log("[✓] Đã đẩy các bản cập nhật dữ liệu lên GitHub thành công!")
            else:
                log(f"[!] Push GitHub không thành công: {p_res.stderr.strip()[:100]}")
    except Exception as ge:
        log(f"[!] Lỗi khi xuất bản lên git: {ge}")

def watch_loop(interval_sec):
    log(f"[*] Bắt đầu chế độ theo dõi tự động (Watch mode). Chu kỳ kiểm tra: {interval_sec} giây ({interval_sec/60:.1f} phút)...")
    log("[*] Nhấn Ctrl+C để dừng.")
    while True:
        try:
            update_once()
        except Exception as e:
            log(f"[!] Ngoại lệ trong vòng lặp cập nhật: {e}")
        time.sleep(interval_sec)

def install_cron(minutes=None, schedule=None):
    python_bin = sys.executable
    script_path = os.path.abspath(__file__)

    # Read existing crontab
    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    current_cron = res.stdout if res.returncode == 0 else ""

    # Remove previous Vietlott entries
    lines = [line for line in current_cron.splitlines() if script_path not in line and "Vietlott 5/35" not in line]

    if schedule:
        lines.append(f"# Vietlott 5/35 Auto Update custom schedule: {schedule}")
        lines.append(f"{schedule} {python_bin} {script_path} >> {LOG_PATH} 2>&1")
        desc = f"theo lịch biểu: {schedule}"
    elif minutes is not None:
        lines.append(f"# Vietlott 5/35 Auto Update every {minutes} mins")
        lines.append(f"*/{minutes} * * * * {python_bin} {script_path} >> {LOG_PATH} 2>&1")
        desc = f"mỗi {minutes} phút"
    else:
        # Mặc định: sau giờ xổ số 13h và 21h hàng ngày (13:15, 13:30, 13:45, 14:00 và 21:15, 21:30, 21:45, 22:00)
        lines.append("# Vietlott 5/35 Auto Update sau giờ xổ số (13h và 21h hàng ngày)")
        lines.append(f"15,30,45 13,21 * * * {python_bin} {script_path} >> {LOG_PATH} 2>&1")
        lines.append(f"0 14,22 * * * {python_bin} {script_path} >> {LOG_PATH} 2>&1")
        desc = "sau giờ xổ số 13h và 21h (13:15, 13:30, 13:45, 14:00 và 21:15, 21:30, 21:45, 22:00 hàng ngày)"

    new_cron = "\n".join(lines).strip() + "\n"
    proc = subprocess.Popen(["crontab", "-"], stdin=subprocess.PIPE, text=True)
    proc.communicate(new_cron)
    if proc.returncode == 0:
        log(f"[✓] Đã cài đặt Cron job thành công! Tự động cập nhật {desc}.")
    else:
        log("[!] Cài đặt Cron job thất bại.")

def remove_cron():
    script_path = os.path.abspath(__file__)
    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    if res.returncode != 0:
        log("[-] Hiện không có crontab nào được cài đặt.")
        return
        
    current_cron = res.stdout
    lines = [line for line in current_cron.splitlines() if script_path not in line and "Vietlott 5/35" not in line]
    new_cron = "\n".join(lines).strip()
    if new_cron:
        new_cron += "\n"
        proc = subprocess.Popen(["crontab", "-"], stdin=subprocess.PIPE, text=True)
        proc.communicate(new_cron)
    else:
        subprocess.run(["crontab", "-r"])
    log("[✓] Đã gỡ bỏ Cron job tự động cập nhật.")

def show_status():
    print("=== TRẠNG THÁI HỆ THỐNG XSTK (VIETLOTT 5/35) ===")
    if os.path.exists(DB_PATH):
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        total = cur.execute("SELECT count(*) FROM draws").fetchone()[0]
        first = cur.execute("SELECT draw_code, date, numbers_str FROM draws ORDER BY draw_id ASC LIMIT 1").fetchone()
        last = cur.execute("SELECT draw_code, date, numbers_str FROM draws ORDER BY draw_id DESC LIMIT 1").fetchone()
        conn.close()
        print(f"• Cơ sở dữ liệu: {DB_PATH}")
        print(f"• Tổng số kỳ:    {total}")
        print(f"• Kỳ đầu tiên:   #{first[0]} ({first[1]}) -> {first[2]}")
        print(f"• Kỳ mới nhất:   #{last[0]} ({last[1]}) -> {last[2]}")
    else:
        print("• Cơ sở dữ liệu: Chưa khởi tạo.")

    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    script_path = os.path.abspath(__file__)
    if res.returncode == 0 and script_path in res.stdout:
        cron_lines = [l for l in res.stdout.splitlines() if script_path in l]
        cron_summary = "; ".join([" ".join(l.split()[:5]) for l in cron_lines])
        print(f"• Lịch tự động (Cron): ĐANG BẬT ({cron_summary})")
    else:
        print("• Lịch tự động (Cron): TẮT")
        
    if os.path.exists(LOG_PATH):
        print(f"• File nhật ký (Log):  {LOG_PATH}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tự động kiểm tra và cập nhật kết quả Vietlott 5/35 sau mỗi kỳ")
    parser.add_argument("--watch", action="store_true", help="Chạy ngầm liên tục theo chu kỳ")
    parser.add_argument("--interval", type=int, default=1800, help="Khoảng thời gian kiểm tra lại (giây, mặc định 1800s = 30 phút)")
    parser.add_argument("--install-cron", action="store_true", help="Cài đặt lịch tự động vào crontab (mặc định sau giờ xổ số 13h và 21h)")
    parser.add_argument("--cron-minutes", type=int, default=None, help="Chu kỳ phút cho Cron job (tùy chọn)")
    parser.add_argument("--cron-schedule", type=str, default=None, help="Biểu thức cron tùy chỉnh (ví dụ: '15,30,45 13,21 * * *')")
    parser.add_argument("--remove-cron", action="store_true", help="Gỡ bỏ Cron job tự động")
    parser.add_argument("--status", action="store_true", help="Xem trạng thái dữ liệu và lịch cập nhật")
    
    args = parser.parse_args()
    
    if args.install_cron:
        install_cron(minutes=args.cron_minutes, schedule=args.cron_schedule)
    elif args.remove_cron:
        remove_cron()
    elif args.status:
        show_status()
    elif args.watch:
        watch_loop(args.interval)
    else:
        try:
            success = update_once()
        except Exception as update_error:
            report_github_action_error(f"Unhandled updater exception: {update_error}")
            raise
        if success is False:
            sys.exit(1)
