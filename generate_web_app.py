import json
import math
import os
import subprocess
import sys
from qr_filter import (
    ALLOWED_ODDS, CALIBRATION_LAST_DRAW, EMPIRICAL_INV_COV, EMPIRICAL_MU,
    INV_COV, MAX_SUGGESTIONS, MAX_Z_ABS, MIN_ENTROPY, MIN_SQS, MU,
    QR75_THRESHOLD, Z_SUM_MEAN, Z_SUM_STD,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
APP_VERSION = "v3.2"

with open(os.path.join(BASE_DIR, "top10_adaptive.js"), encoding="utf-8") as f:
    top10_adaptive = f.read()

with open(os.path.join(BASE_DIR, "top10_special.js"), encoding="utf-8") as f:
    top10_special = f.read()

with open(os.path.join(BASE_DIR, "vietlott_535.json"), "r", encoding="utf-8") as f:
    draws_data = json.load(f)

total_draws = len(draws_data)


def render_top10_duel(page):
    """Score the page being built, not yesterday's index.html or localStorage."""
    try:
        run = subprocess.run(
            ["node", "top10_qa.js", "--duel", "--stdin"], input=page,
            text=True, capture_output=True, cwd=BASE_DIR, check=True,
        )
    except FileNotFoundError:
        return '<p class="text-amber-300 text-sm">Chưa chấm tiến cứu: cần Node.js khi tạo trang.</p>'
    except subprocess.CalledProcessError as error:
        print(error.stderr, file=sys.stderr)
        return '<p class="text-amber-300 text-sm">Tạm dừng chấm tiến cứu. Kiểm tra dữ liệu, mốc khóa và mã đánh giá.</p>'

    data = json.loads(run.stdout)
    duel = data["duel"]
    report = os.path.join(BASE_DIR, "reports", "top10_duel_1084.json")
    staged = f"{report}.{os.getpid()}.tmp"
    with open(staged, "w", encoding="utf-8") as stream:
        stream.write(run.stdout)
    os.replace(staged, report)
    n = data["n"]
    first = data["lock"]["last"] + 1
    minimum = duel["minimum"]
    period = f'#{first}–#{data["last"]}' if n else f'Chờ kỳ #{first}'
    verdict = {"pending": "Chưa có kết quả", "keep": "Giữ v2.9", "review": "Đủ điều kiện xem xét"}[duel["decision"]]
    names = {"bias": "Bias W20", "blend": "Phối W10/W20", "adaptive": "Tự học mềm", "hard": "Tự học tối đa"}
    stats = {item["mode"]: item for item in data.get("comparisons", [])}
    rows = []
    for case in duel["cases"]:
        mode = case["mode"]
        delta = f'{100 * stats[mode]["delta3"]:+.4f}' if n else '—'
        log_e = f'{case["logE"]:+.3f}' if n else '—'
        status = 'Xem xét' if case["eligible"] else 'Chưa đạt' if n else 'Chờ'
        rows.append(f'<tr class="border-t border-brand-border"><th class="py-2 text-left font-medium">{names[mode]}</th>'
                    f'<td class="pl-2">{delta}</td><td class="pl-2">{log_e}</td><td class="pl-2">{status}</td></tr>')
    scores = (f'V2.9 W20: {100 * data["v29"]["pair3"]:.3f}% cặp khớp ≥3. '
              f'Điểm log dự báo so với đều: {data["logGainVsUniform"]:+.3f}.') if n else (
              'Các kỳ đến #1084 chỉ dùng làm lịch sử. Chưa có bằng chứng từ kỳ mới.')
    return f"""
        <details id="top10Duel" class="rounded-2xl border border-brand-border bg-brand-card p-4 text-xs text-gray-300">
            <summary class="cursor-pointer font-semibold text-brand-primary text-sm">
                Thi đấu tiến cứu · {period} · {n} kỳ mới · {verdict}
            </summary>
            <p class="mt-3">Mục tiêu: đánh bại v2.9 W20 trên những kỳ chưa từng nhìn thấy. Cùng tổng, cùng Vé 2, mỗi phương án chỉ dùng hai vé.</p>
            <p class="mt-2 text-brand-secondary">{scores}</p>
            <div class="overflow-x-auto my-3">
                <table class="w-full text-right whitespace-nowrap">
                    <thead class="text-gray-400"><tr><th class="text-left py-2">Vé 1</th><th>Δ ≥3</th><th>log E</th><th>Đánh giá</th></tr></thead>
                    <tbody>{''.join(rows)}</tbody>
                </table>
            </div>
            <p>Δ là mức tăng ước tính so với v2.9, tính bằng điểm phần trăm, khi ít nhất một vé khớp ≥3 số chính.</p>
            <p class="mt-2">Cần ít nhất {minimum} kỳ mới, Δ ≥ {100 * duel["minLift"]:.2f} điểm %, cận dưới 95% đã hiệu chỉnh &gt; 0 và log E ≥ {math.log(duel["threshold"]):.3f}. Riêng hai chế độ tự học còn cần điểm log dự báo ≥ {math.log(duel["minLikelihoodRatio"]):.3f}.</p>
            <p class="mt-2 text-gray-400">Chỉ chấm dữ liệu khi tạo trang. Kỳ nhập trên thiết bị và số lần bấm tạo vé không được tính. Đạt ngưỡng chỉ để xem xét, không tự đổi mặc định.</p>
        </details>
    """

html_content = f"""<!DOCTYPE html>
<html lang="vi" class="dark">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
    <meta http-equiv="Pragma" content="no-cache">
    <meta http-equiv="Expires" content="0">
    <title>XSTK - Vietlott Lotto 5/35 | Gợi ý vé theo mô hình &amp; 2 vé rời nhau</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Chart.js -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script>
        tailwind.config = {{
            darkMode: 'class',
            theme: {{
                extend: {{
                    colors: {{
                        brand: {{
                            primary: '#89b4fa',
                            secondary: '#a6e3a1',
                            accent: '#f38ba8',
                            dark: '#1e1e2e',
                            card: '#181825',
                            border: '#313244'
                        }}
                    }}
                }}
            }}
        }}
    </script>
    <style>
        body {{
            background-color: #11111b;
            color: #cdd6f4;
            font-family: system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            -webkit-tap-highlight-color: transparent;
        }}
        .ball {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 2.5rem;
            height: 2.5rem;
            border-radius: 9999px;
            font-weight: 700;
            font-size: 1.05rem;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.3);
        }}
        .ball-main {{
            background: linear-gradient(135deg, #89b4fa 0%, #3b82f6 100%);
            color: #11111b;
        }}
        .ball-special {{
            background: linear-gradient(135deg, #f38ba8 0%, #ef4444 100%);
            color: #ffffff;
        }}
        .ball-sm {{
            width: 2.1rem;
            height: 2.1rem;
            font-size: 0.9rem;
        }}
        .no-scrollbar::-webkit-scrollbar {{
            display: none;
        }}
        .no-scrollbar {{
            -ms-overflow-style: none;
            scrollbar-width: none;
        }}
        @keyframes slideDown {{
            from {{ transform: translateY(-100%); opacity: 0; }}
            to {{ transform: translateY(0); opacity: 1; }}
        }}
        .toast-animate {{
            animation: slideDown 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
        }}
    </style>
</head>
<body class="p-3 md:p-6 max-w-7xl mx-auto space-y-6">

    <!-- Toast Notification Container (Mobile Friendly) -->
    <div id="toastContainer" class="fixed top-4 left-4 right-4 z-50 pointer-events-none flex justify-center hidden">
        <div id="toastBody" class="max-w-md w-full p-4 rounded-xl shadow-2xl border text-sm font-bold flex items-center justify-between gap-3 toast-animate pointer-events-auto bg-brand-card border-brand-primary text-gray-200">
            <span id="toastMsg">Thông báo</span>
            <button onclick="hideToast()" class="text-gray-400 hover:text-white text-lg font-bold p-1">✕</button>
        </div>
    </div>

    <!-- UPDATE MODAL (MOBILE FRIENDLY) -->
    <div id="updateModal" class="fixed inset-0 bg-black/70 backdrop-blur-sm z-40 hidden flex items-center justify-center p-4">
        <div class="bg-brand-card border border-brand-border rounded-2xl max-w-lg w-full p-5 md:p-6 shadow-2xl space-y-5 max-h-[90vh] overflow-y-auto">
            <div class="flex items-center justify-between border-b border-brand-border pb-3">
                <h3 class="text-lg font-extrabold text-brand-primary flex items-center gap-2">
                    🔄 Trung Tâm Cập Nhật Kỳ Mới
                </h3>
                <button onclick="closeUpdateModal()" class="text-gray-400 hover:text-white text-xl font-bold p-1">✕</button>
            </div>

            <!-- Current status summary -->
            <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border text-xs space-y-1">
                <div class="flex justify-between">
                    <span class="text-gray-400">Kỳ mới nhất trên máy:</span>
                    <strong id="modalLatestCode" class="text-brand-secondary">#00000</strong>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-400">Ngày quay:</span>
                    <span id="modalLatestDate" class="text-gray-300">--/--/----</span>
                </div>
                <div class="flex justify-between">
                    <span class="text-gray-400">Tổng số kỳ hiện có:</span>
                    <span id="modalTotalDraws" class="text-gray-200 font-bold">{total_draws}</span>
                </div>
            </div>

            <!-- Option 1: Cloud Sync -->
            <div class="space-y-2">
                <h4 class="text-xs font-bold uppercase tracking-wider text-gray-400">☁️ Tùy Chọn 1: Đồng Bộ Từ Kho GitHub</h4>
                <p class="text-xs text-gray-400">
                    Tải dữ liệu các kỳ quay mới nhất đã được cập nhật trên kho GitHub:
                </p>
                <div class="flex flex-wrap gap-2">
                    <button id="btnSyncCloud" onclick="syncFromCloud()" class="flex-1 px-4 py-2.5 bg-blue-600 hover:bg-blue-500 active:scale-95 text-white font-bold rounded-xl text-xs md:text-sm transition flex items-center justify-center gap-2 shadow-md">
                        <span id="syncSpinner" class="hidden">⏳</span> 🔄 Đồng Bộ Từ GitHub
                    </button>
                </div>
                <p class="text-[10px] text-gray-500 italic">
                    * GitHub Actions kiểm tra dữ liệu Vietlott theo lịch; không cần máy cá nhân hoặc WSL chạy.
                </p>
            </div>

            <div class="relative flex py-1 items-center">
                <div class="flex-grow border-t border-brand-border"></div>
                <span class="flex-shrink mx-3 text-gray-500 text-xs uppercase font-bold">HOẶC</span>
                <div class="flex-grow border-t border-brand-border"></div>
            </div>

            <!-- Option 2: Quick manual entry -->
            <div class="space-y-3">
                <h4 class="text-xs font-bold uppercase tracking-wider text-gray-400">📱 Tùy Chọn 2: Nhập Nhanh Kỳ Vừa Quay Trên ĐT</h4>
                <p class="text-xs text-gray-400">
                    Điền hoặc dán kết quả vừa quay (Lưu trực tiếp vào bộ nhớ điện thoại):
                </p>
                <div class="grid grid-cols-2 gap-2 text-xs">
                    <div>
                        <label class="text-gray-400 block mb-1">Mã kỳ (vd: 00966):</label>
                        <input id="inputNewCode" type="text" class="w-full p-2 bg-brand-dark border border-brand-border rounded-lg text-gray-200 font-bold text-center">
                    </div>
                    <div>
                        <label class="text-gray-400 block mb-1">Ngày quay:</label>
                        <input id="inputNewDate" type="text" class="w-full p-2 bg-brand-dark border border-brand-border rounded-lg text-gray-200 font-bold text-center">
                    </div>
                </div>

                <div>
                    <label class="text-gray-400 block mb-1 text-xs">Dán nhanh cả chuỗi (vd: 01 05 10 12 14 | 03):</label>
                    <input id="inputQuickPaste" type="text" placeholder="Dán chuỗi số kết quả vào đây..." oninput="handleQuickPaste(this.value)" class="w-full p-2 bg-brand-dark border border-brand-border rounded-lg text-gray-200 text-xs">
                </div>

                <div>
                    <label class="text-gray-400 block mb-1 text-xs">Hoặc gõ từng ô (5 số chính + 1 số ĐB):</label>
                    <div class="flex items-center gap-1.5 justify-between">
                        <input id="inN1" type="number" inputmode="numeric" min="1" max="35" placeholder="01" oninput="handleBallInput(this, 'inN2')" class="w-10 h-10 text-center font-bold bg-brand-dark border border-brand-border rounded-lg text-sm">
                        <input id="inN2" type="number" inputmode="numeric" min="1" max="35" placeholder="02" oninput="handleBallInput(this, 'inN3')" class="w-10 h-10 text-center font-bold bg-brand-dark border border-brand-border rounded-lg text-sm">
                        <input id="inN3" type="number" inputmode="numeric" min="1" max="35" placeholder="03" oninput="handleBallInput(this, 'inN4')" class="w-10 h-10 text-center font-bold bg-brand-dark border border-brand-border rounded-lg text-sm">
                        <input id="inN4" type="number" inputmode="numeric" min="1" max="35" placeholder="04" oninput="handleBallInput(this, 'inN5')" class="w-10 h-10 text-center font-bold bg-brand-dark border border-brand-border rounded-lg text-sm">
                        <input id="inN5" type="number" inputmode="numeric" min="1" max="35" placeholder="05" oninput="handleBallInput(this, 'inNS')" class="w-10 h-10 text-center font-bold bg-brand-dark border border-brand-border rounded-lg text-sm">
                        <span class="text-brand-accent font-bold">|</span>
                        <input id="inNS" type="number" inputmode="numeric" min="1" max="12" placeholder="ĐB" class="w-11 h-10 text-center font-bold bg-brand-dark border-2 border-brand-accent text-brand-accent rounded-lg text-sm">
                    </div>
                </div>

                <div id="modalNotice" class="text-xs font-semibold text-center hidden p-2 rounded-lg"></div>

                <button onclick="saveManualDraw()" class="w-full py-2.5 bg-emerald-700 hover:bg-emerald-600 active:scale-95 text-white font-bold rounded-xl text-xs md:text-sm transition flex items-center justify-center gap-2 shadow-lg">
                    💾 Lưu Kỳ Này Vào Điện Thoại
                </button>
            </div>

            <!-- Clear cache option -->
            <div class="border-t border-brand-border pt-3 flex justify-between items-center text-xs">
                <span class="text-gray-500">Đặt lại bộ nhớ cục bộ:</span>
                <button onclick="resetLocalStorageDraws()" class="text-red-400 hover:text-red-300 underline font-semibold">
                    Xóa dữ liệu lưu tạm
                </button>
            </div>
        </div>
    </div>

    <!-- Header Section -->
    <header class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 pb-4 border-b border-brand-border">
        <div>
            <h1 class="text-2xl md:text-3xl font-extrabold text-brand-primary flex items-center gap-2">
                🎯 XSTK - Vietlott Lotto 5/35 <span class="text-xs px-2 py-0.5 rounded bg-blue-900/60 text-blue-300 font-mono">{APP_VERSION}</span>
            </h1>
            <p class="text-xs md:text-sm text-gray-400 mt-1">
                Gợi ý vé theo mô hình thực nghiệm kỳ 1–{CALIBRATION_LAST_DRAW} &bull; 2 vé chính rời nhau &bull; không tăng xác suất trúng
            </p>
        </div>
        <div class="flex flex-wrap items-center justify-center gap-2.5 w-full md:w-auto">
            <span id="headerStatus" class="px-3 py-1.5 bg-green-900/40 text-green-400 border border-green-700/50 rounded-full text-xs font-semibold">
                ● <span id="headerCount">{total_draws}</span> Kỳ Lịch Sử
            </span>
            <button onclick="forceRefreshLatest()" title="Buộc làm mới xóa bộ nhớ đệm trên điện thoại" class="px-3 py-1.5 bg-brand-card hover:bg-slate-700 text-blue-400 border border-blue-500/30 rounded-full text-xs font-semibold flex items-center gap-1 active:scale-95 transition">
                ⚡ Bản Mới
            </button>
            <button id="btnHeaderSync" onclick="syncFromCloud(false)" class="px-3.5 py-2 bg-blue-600 hover:bg-blue-500 active:scale-95 text-white rounded-xl text-xs md:text-sm font-bold transition flex items-center gap-1.5 shadow-lg" title="Cập nhật kỳ mới nhất từ GitHub">
                <span id="headerSyncSpinner" class="hidden">⏳</span> 🔄 Cập Nhật
            </button>
            <button onclick="openUpdateModal()" class="px-3.5 py-2 bg-emerald-700 hover:bg-emerald-600 active:scale-95 text-white rounded-xl text-xs md:text-sm font-bold transition flex items-center gap-1.5 shadow-lg" title="Nhập thủ công hoặc đồng bộ">
                ✍️ Nhập Kỳ Mới
            </button>
            <a href="https://github.com/Gentsleo/xstk" target="_blank" class="px-3.5 py-2 bg-brand-border hover:bg-slate-700 text-gray-200 rounded-xl text-xs md:text-sm font-bold transition flex items-center gap-1.5">
                GitHub
            </a>
        </div>
    </header>

    <!-- Navigation Tabs -->
    <div class="flex border-b border-brand-border gap-1 md:gap-2 text-xs md:text-sm font-bold overflow-x-auto no-scrollbar">
        <button onclick="switchTab('tab-eval')" id="btn-eval" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-brand-primary text-brand-primary flex items-center gap-1.5">
            🔍 Đánh Giá Cấu Trúc Bộ Số
        </button>
        <button onclick="switchTab('tab-wheel')" id="btn-wheel" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-transparent text-gray-400 hover:text-gray-200 flex items-center gap-1.5">
            🎯 Hai Vé Mô Hình Rời Nhau
        </button>
        <button onclick="switchTab('tab-top10-z')" id="btn-top10-z" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-transparent text-gray-400 hover:text-gray-200 flex items-center gap-1.5">
            🏆 Hai Vé Top 10 Z
        </button>
        <button onclick="switchTab('tab-gen')" id="btn-gen" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-transparent text-gray-400 hover:text-gray-200 flex items-center gap-1.5">
            ⚡ Gợi Ý Vé Theo Mô Hình
        </button>
        <button onclick="switchTab('tab-history')" id="btn-history" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-transparent text-gray-400 hover:text-gray-200 flex items-center gap-1.5">
            📊 <span id="tabHistoryTitle">Lịch Sử ({total_draws} Kỳ)</span>
        </button>
        <button onclick="switchTab('tab-stats')" id="btn-stats" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-transparent text-gray-400 hover:text-gray-200 flex items-center gap-1.5">
            📈 Biểu Đồ Thống Kê
        </button>
        <button onclick="switchTab('tab-qr-theory')" id="btn-qr-theory" class="tab-btn whitespace-nowrap px-4 py-3 border-b-2 border-transparent text-gray-400 hover:text-gray-200 flex items-center gap-1.5">
            📐 Cách Tính &amp; Xác Suất
        </button>
    </div>

    <!-- TAB 1: EVALUATE -->
    <div id="tab-eval" class="tab-content space-y-6">
        <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-3">
            <h2 class="text-base md:text-lg font-bold text-brand-primary">Đánh giá cấu trúc bộ số (nhập liền 12 chữ số hoặc cách nhau)</h2>
            <div class="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
                <div class="relative flex-1">
                    <input id="evalRawInput" type="text" inputmode="numeric" autocomplete="off"
                           oninput="updateEvalPreview()"
                           onkeydown="if (event.key === 'Enter') handleEvaluate()"
                           placeholder="VD: 051920243501 (12 chữ số) hoặc 05 19 20 24 35 | 01"
                           class="w-full h-12 pl-4 pr-10 text-base md:text-lg font-mono font-bold tracking-wider bg-brand-dark border border-brand-border rounded-xl focus:border-brand-primary focus:outline-none text-gray-100 placeholder-gray-500">
                    <button type="button" onclick="clearEvalInput()" title="Xóa nhanh"
                            class="absolute right-2.5 top-1/2 -translate-y-1/2 w-7 h-7 rounded-lg text-gray-400 hover:text-white hover:bg-brand-border transition text-sm font-bold">
                        ✕
                    </button>
                </div>
                <div class="flex gap-2">
                    <button onclick="handleEvaluate()" class="flex-1 sm:flex-none px-5 h-12 bg-brand-primary text-gray-900 font-bold rounded-xl hover:bg-blue-300 active:scale-95 transition shadow-lg whitespace-nowrap">
                        🚀 Xem Điểm
                    </button>
                    <button onclick="fillLatest()" class="flex-1 sm:flex-none px-4 h-12 bg-slate-800 hover:bg-slate-700 text-gray-300 font-bold rounded-xl transition text-xs md:text-sm whitespace-nowrap">
                        Kỳ Mới Nhất
                    </button>
                </div>
            </div>
            <div id="evalParsePreview" class="text-xs text-gray-400 flex flex-wrap items-center gap-2">
                <span>Hỗ trợ nhập liền <strong>12 chữ số</strong> (5 số chính + ĐB, vd <code>051920243501</code>), <strong>10 chữ số</strong> (chỉ 5 số chính), hoặc tách bằng dấu cách / <code>|</code>.</span>
            </div>
        </div>

        <!-- Result Scorecard -->
        <div id="evalResultCard" class="hidden bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-6">
            <div class="flex flex-col md:flex-row justify-between items-start md:items-center border-b border-brand-border pb-6 gap-4">
                <div class="flex items-center gap-4 md:gap-6">
                    <div class="text-center">
                        <span class="text-[11px] text-gray-400 block font-semibold">SQS: ĐIỂM MÔ HÌNH, KHÔNG PHẢI XÁC SUẤT TRÚNG</span>
                        <span id="resSQS" class="text-4xl md:text-5xl font-extrabold text-brand-secondary">-- / 100</span>
                    </div>
                    <div>
                        <span id="resBadge" class="px-3 py-1 rounded-lg text-xs md:text-sm font-bold uppercase tracking-wider">--</span>
                        <p id="resDesc" class="text-xs md:text-sm text-gray-300 mt-2 max-w-xl">--</p>
                    </div>
                </div>
                <div id="resBallsDisplay" class="flex flex-wrap items-center gap-1.5 md:gap-2"></div>
            </div>

            <!-- Descriptive historical and range indicators; not scoring inputs -->
            <div class="grid grid-cols-1 md:grid-cols-3 gap-3 md:gap-4 border-b border-brand-border pb-5">
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Trùng số chính kỳ trước</span>
                    <span id="resRepeat" class="text-base font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Chỉ để đối chiếu; không ảnh hưởng SQS</span>
                </div>
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Tổng số kỳ chưa xuất hiện</span>
                    <span id="resSkipSum" class="text-base font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Thống kê lịch sử, không dự đoán kỳ tiếp theo</span>
                </div>
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Số chính trong dải 32–35</span>
                    <span id="resAntiCluster" class="text-base font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Không đảm bảo giải độc quyền</span>
                </div>
            </div>

            <!-- Metric Grid v1 Foundations -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-4">
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Tổng Điểm 5 Số</span>
                    <span id="resSum" class="text-lg md:text-xl font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Trung bình lý thuyết: 90; mô hình dùng dữ liệu kỳ 1–{CALIBRATION_LAST_DRAW}</span>
                </div>
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Tỷ Lệ Chẵn / Lẻ</span>
                    <span id="resParity" class="text-lg md:text-xl font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Trung bình lý thuyết: 18/7 số lẻ</span>
                </div>
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Mahalanobis Lý Thuyết (D²_LT)</span>
                    <span id="resDM" class="text-lg md:text-xl font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Ngưỡng QR75: ≤ {QR75_THRESHOLD:.4f} (0 bias lịch sử)</span>
                </div>
                <div class="bg-brand-dark p-3.5 rounded-xl border border-brand-border">
                    <span class="text-[11px] text-gray-400 block">Gap Entropy (H)</span>
                    <span id="resEntropy" class="text-lg md:text-xl font-bold text-gray-200 mt-1 block">--</span>
                    <span class="text-[10px] text-gray-500">Tối đa: 1.79</span>
                </div>
            </div>
        </div>
    </div>

    <!-- TAB 2: TWO DISJOINT TICKETS -->
    <div id="tab-wheel" class="tab-content hidden space-y-6">
        <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-4">
            <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div>
                    <h2 class="text-lg md:text-xl font-extrabold text-brand-primary flex items-center gap-2">
                        🎯 Chọn Hai Vé Chính Rời Nhau Theo Mô Hình
                    </h2>
                    <p class="text-xs md:text-sm text-gray-400 mt-1">
                        Lấy mẫu bộ chính ngẫu nhiên, chỉ nhận bộ đạt cổng lọc <strong>QR75 (D²_LT ≤ {QR75_THRESHOLD:.4f}) + |Z| ≤ {MAX_Z_ABS:g} + Chẵn/Lẻ 2-3 hoặc 3-2</strong>, rồi ghép hai bộ không trùng số chính. Số đặc biệt lấy đều, độc lập trong 1–12 sau khi chọn bộ chính; mô hình không làm tăng xác suất trúng của từng vé.
                    </p>
                </div>
                <button onclick="handleGenerateWheel()" class="px-5 py-3 bg-brand-primary text-gray-900 font-extrabold rounded-xl hover:bg-blue-300 active:scale-95 transition shadow-lg text-xs md:text-sm flex items-center gap-2">
                    🎲 Gợi Ý 2 Vé Rời Nhau
                </button>
            </div>

            <!-- Guarantee highlight box -->
            <div class="bg-blue-950/40 border border-blue-800/60 rounded-xl p-4 text-xs md:text-sm text-blue-200 space-y-1.5">
                <div class="font-extrabold flex items-center gap-1.5 text-blue-300">
                    💡 BẢO ĐẢM CÓ ĐIỀU KIỆN (chỉ xét 5 số chính):
                </div>
                <p>
                    Hai vé chứa hai nhóm 5 số chính rời nhau trong bể 10 số. <strong>Nếu cả 5 số chính quay ra đều nằm trong bể</strong>, ít nhất một vé khớp ≥ 3 số chính. Với hai vé cố định, xác suất vô điều kiện có ít nhất một vé khớp ≥ 3 số chính là 9002/324632 ≈ 2,773% (không phải 100%).
                </p>
                <div class="text-[11px] text-blue-400 font-semibold">
                    Mỗi vé 5+1 cụ thể có xác suất trúng đúng cả 5 số chính và số đặc biệt là 1/(324632 × 12) = 1/3.895.584. Hai số đặc biệt được chọn đều và độc lập trong 1–12, có thể trùng nhau hoặc trùng số chính; không làm tăng xác suất của từng vé.
                </div>
            </div>
        </div>

        <!-- Wheel Display Container -->
        <div id="wheelContainer" class="hidden space-y-6">
            <!-- Pool 10 numbers card -->
            <div class="bg-brand-card border border-brand-border rounded-2xl p-5 shadow-xl space-y-3">
                <div class="flex flex-col sm:flex-row justify-between sm:items-center gap-2 border-b border-brand-border pb-3">
                    <span class="text-xs font-bold text-gray-400 uppercase tracking-wider">
                        BỂ 10 SỐ TỪ HAI VÉ RỜI NHAU:
                    </span>
                    <span id="wheelPoolMetrics" class="text-xs font-semibold text-brand-secondary">--</span>
                </div>
                <div id="wheelPoolBalls" class="flex flex-wrap gap-2 pt-1"></div>
            </div>

            <!-- 2 Tickets Cards -->
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <!-- Ticket 1 -->
                <div class="bg-brand-card border border-brand-border rounded-2xl p-5 shadow-xl space-y-4">
                    <div class="flex justify-between items-center border-b border-brand-border pb-3">
                        <span class="text-sm font-bold text-brand-primary">🎫 VÉ SỐ 1</span>
                        <span id="t1Badge" class="px-2.5 py-0.5 rounded-lg text-xs font-bold bg-green-900/40 text-green-300 border border-green-700">SQS: --</span>
                    </div>
                    <div id="t1Balls" class="flex items-center gap-2"></div>
                    <div class="text-xs space-y-1 text-gray-400 bg-brand-dark p-3 rounded-xl border border-brand-border">
                        <div class="flex justify-between"><span>Tổng 5 số:</span><strong id="t1Sum" class="text-gray-200">--</strong></div>
                        <div class="flex justify-between"><span>Chẵn / Lẻ:</span><span id="t1Parity" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Tổng kỳ chưa xuất hiện:</span><span id="t1SkipSum" class="text-brand-secondary">--</span></div>
                        <div class="flex justify-between"><span>Trùng kỳ trước:</span><span id="t1Repeat" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Bộ lọc mô hình:</span><span id="t1QR" class="text-gray-300">--</span></div>
                    </div>
                    <button id="btnAddWheelT1" onclick="addSingleWheelTicketToList(0)" class="w-full py-2.5 bg-brand-primary hover:bg-blue-300 active:scale-95 text-gray-900 font-extrabold rounded-xl transition text-xs md:text-sm flex items-center justify-center gap-1.5 shadow">
                        ➕ Thêm Vé 1 Vào List
                    </button>
                </div>

                <!-- Ticket 2 -->
                <div class="bg-brand-card border border-brand-border rounded-2xl p-5 shadow-xl space-y-4">
                    <div class="flex justify-between items-center border-b border-brand-border pb-3">
                        <span class="text-sm font-bold text-brand-primary">🎫 VÉ SỐ 2</span>
                        <span id="t2Badge" class="px-2.5 py-0.5 rounded-lg text-xs font-bold bg-green-900/40 text-green-300 border border-green-700">SQS: --</span>
                    </div>
                    <div id="t2Balls" class="flex items-center gap-2"></div>
                    <div class="text-xs space-y-1 text-gray-400 bg-brand-dark p-3 rounded-xl border border-brand-border">
                        <div class="flex justify-between"><span>Tổng 5 số:</span><strong id="t2Sum" class="text-gray-200">--</strong></div>
                        <div class="flex justify-between"><span>Chẵn / Lẻ:</span><span id="t2Parity" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Tổng kỳ chưa xuất hiện:</span><span id="t2SkipSum" class="text-brand-secondary">--</span></div>
                        <div class="flex justify-between"><span>Trùng kỳ trước:</span><span id="t2Repeat" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Bộ lọc mô hình:</span><span id="t2QR" class="text-gray-300">--</span></div>
                    </div>
                    <button id="btnAddWheelT2" onclick="addSingleWheelTicketToList(1)" class="w-full py-2.5 bg-brand-primary hover:bg-blue-300 active:scale-95 text-gray-900 font-extrabold rounded-xl transition text-xs md:text-sm flex items-center justify-center gap-1.5 shadow">
                        ➕ Thêm Vé 2 Vào List
                    </button>
                </div>
            </div>

            <!-- Action button to copy both tickets -->
            <div class="flex justify-center">
                <button onclick="copyWheelTickets()" class="px-6 py-3 bg-emerald-700 hover:bg-emerald-600 active:scale-95 text-white font-extrabold rounded-xl transition shadow-lg text-sm flex items-center gap-2">
                    📋 Sao Chép 2 Vé Để Mua Ngay
                </button>
            </div>
        </div>

        <!-- Saved Wheel List (inline right below in the same tab) -->
        <div id="wheelListSection" class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-4">
            <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 border-b border-brand-border pb-3">
                <div>
                    <h3 class="text-sm md:text-base font-extrabold text-brand-secondary flex items-center gap-2">
                        📝 Danh Sách Vé Đã Chọn (<span id="wheelListCount">0</span>)
                    </h3>
                    <p class="text-[11px] text-gray-400 mt-0.5">
                        Chọn 1 trong 2 vé ở trên để thêm vào danh sách; khi tạo cặp vé mới vẫn có thể thêm tiếp vào đây.
                    </p>
                </div>
                <div id="wheelListActions" class="hidden flex flex-wrap items-center gap-2">
                    <button onclick="copyWheelList()" class="px-3.5 py-2 bg-emerald-700 hover:bg-emerald-600 active:scale-95 text-white font-bold rounded-xl transition text-xs flex items-center gap-1.5 shadow">
                        📋 Sao Chép Cả List
                    </button>
                    <button onclick="clearWheelList()" class="px-3.5 py-2 bg-red-900/60 hover:bg-red-800/80 active:scale-95 text-red-200 border border-red-700/60 font-bold rounded-xl transition text-xs flex items-center gap-1.5">
                        🗑️ Xóa Hết
                    </button>
                </div>
            </div>
            <div id="wheelListEmpty" class="text-xs text-gray-500 italic bg-brand-dark border border-dashed border-brand-border rounded-xl p-4 text-center">
                Chưa có vé nào trong danh sách. Hãy bấm <strong>"➕ Thêm Vé 1 Vào List"</strong> hoặc <strong>"➕ Thêm Vé 2 Vào List"</strong> ở trên.
            </div>
            <div id="wheelListTableWrap" class="hidden bg-brand-dark border border-brand-border rounded-xl overflow-x-auto">
                <table class="w-full text-left text-xs md:text-sm">
                    <thead class="bg-brand-border text-gray-300 font-bold">
                        <tr>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">STT</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Bộ Số (5 Chính | ĐB)</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Tổng</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Điểm Z</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">SQS</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Entropy (H)</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap text-right">Thao Tác</th>
                        </tr>
                    </thead>
                    <tbody id="wheelSavedList" class="divide-y divide-brand-border"></tbody>
                </table>
            </div>
        </div>
    </div>

    <!-- TAB 2B: TWO DISJOINT TICKETS IN TOP 10 Z_SUM -->
    <div id="tab-top10-z" class="tab-content hidden space-y-6">
        <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-4">
            <div class="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
                <div>
                    <h2 class="text-lg md:text-xl font-extrabold text-brand-primary flex items-center gap-2">
                        🏆 Hai vé Top 10 Z
                    </h2>
                    <p class="text-xs md:text-sm text-gray-400 mt-1">
                        Hai vé dùng 10 số chính khác nhau và hai số đặc biệt khác nhau. Mỗi vé thuộc Top 10 tổng, đạt QR75, |Z| ≤ 1 và có 2 hoặc 3 số lẻ. Ưu tiên hai phía G− (tổng &lt; 90) và G+ (tổng ≥ 90).
                    </p>
                </div>
                <div class="flex flex-wrap items-center gap-2.5 w-full md:w-auto md:shrink-0 md:max-w-sm">
                    <select id="top10zMode" aria-label="Cách chọn hai vé" onchange="handleGenerateTop10ZWheel()" class="max-w-full px-3 py-2.5 bg-brand-dark border border-brand-border text-gray-200 font-bold rounded-xl text-xs md:text-sm">
                        <option value="mixed">1 vé ưu tiên Top 10 + 1 vé gốc</option>
                        <option value="bias">Bias bóng theo W + 1 vé gốc (thử nghiệm)</option>
                        <option value="blend">Phối W10/W20 + 1 vé gốc</option>
                        <option value="adaptive">Tự học · chọn mềm + 1 vé gốc</option>
                        <option value="hard">Tự học · tối đa ≥3 + 1 vé gốc</option>
                        <option value="original">2 vé gốc (v2.8)</option>
                    </select>
                    <select id="top10zWindowSelect" aria-label="Khung co giãn" onchange="handleGenerateTop10ZWheel()" class="max-w-full px-3 py-2.5 bg-brand-dark border border-brand-border text-gray-200 font-bold rounded-xl text-xs md:text-sm">
                        <option value="5">5 kỳ gần nhất</option>
                        <option value="10">10 kỳ gần nhất</option>
                        <option value="15">15 kỳ gần nhất</option>
                        <option value="20" selected>20 kỳ gần nhất</option>
                        <option value="25">25 kỳ gần nhất</option>
                        <option value="30">30 kỳ gần nhất</option>
                        <option value="35">35 kỳ gần nhất</option>
                        <option value="40">40 kỳ gần nhất</option>
                        <option value="45">45 kỳ gần nhất</option>
                        <option value="50">50 kỳ gần nhất</option>
                        <option value="0">Tắt trọng số gần đây</option>
                    </select>
                    <span id="top10zPoolWindow" class="hidden text-xs text-gray-400">Tổng và vé gốc: W20</span>
                    <button onclick="handleGenerateTop10ZWheel()" class="px-5 py-3 bg-brand-primary text-gray-900 font-extrabold rounded-xl hover:bg-blue-300 active:scale-95 transition shadow-lg text-xs md:text-sm flex items-center gap-2">
                        🎲 Gợi Ý 2 Vé Top 10 Z
                    </button>
                </div>
            </div>

            <div class="bg-blue-950/40 border border-blue-800/60 rounded-xl p-4 text-xs md:text-sm text-blue-200 space-y-1.5">
                <p id="top10zElasticSummary" class="text-amber-200/90 font-medium" role="status"></p>
                <div id="top10zLearning" class="hidden rounded-xl bg-brand-dark p-3 space-y-2">
                    <div id="top10zLearnerStatus" class="font-semibold text-gray-200"></div>
                    <div id="top10zShares" class="flex flex-wrap gap-1.5"></div>
                    <p class="text-gray-400">Điểm log so với chọn đều trên 5 số chính: dương là dự báo tốt hơn, âm là kém hơn trong các kỳ đã chấm. Tạo lại vé không làm mô hình học thêm.</p>
                </div>
                <details>
                    <summary class="cursor-pointer font-bold">Cách chọn vé và giới hạn xác suất</summary>
                    <p class="mt-2">Cặp gốc: rút 10 số theo trọng số từng bóng, xét 126 cách chia và ưu tiên giữ cặp liền nhau hoặc từng xuất hiện cùng nhau. Không ép mỗi vùng phải có một số.</p>
                    <p class="mt-2">Chế độ kết hợp giữ nguyên một vé gốc. Vé ưu tiên rút tổng theo số lần xuất hiện toàn lịch sử, cộng thêm một lần cho mỗi lần xuất hiện trong khung đã chọn. Với tổng đó, bộ gần trung vị SQS và H được ưu tiên theo độ rộng P25–P75. Ngoài khoảng vẫn có thể được chọn.</p>
                    <p class="mt-2">Bias bóng theo W (thử nghiệm): trong cùng tổng, Vé 1 còn được ưu tiên theo tích trọng số 5 bóng của bể gốc. Không loại thêm bộ nào. Tắt trọng số gần đây để trở về cách chọn của v2.9.</p>
                    <p class="mt-2">Ba chế độ thử nghiệm W10/W20 giữ tổng và Vé 2 theo W20. Phối W10/W20 dùng trung bình nhân trọng số bóng. Tự học chấm 7 cách dự báo sau mỗi kết quả. Chọn mềm ưu tiên điểm khớp ≥3 và SQS/H; tối đa chỉ lấy bộ có điểm khớp ≥3 cao nhất trong cùng tổng, phân hạng hòa bằng SQS/H. Đây là điểm theo mô hình, chưa phải lợi thế thực tế.</p>
                    <p class="mt-2">Nếu cả 5 số quay ra đều trong bể 10 số, ít nhất một vé khớp ≥ 3 số chính. Xác suất khớp ≥ 3 số khi chưa biết kết quả là 9.002/324.632 ≈ 2,773% cho cả cặp. Trọng số chỉ thay đổi cách chọn, không làm tăng xác suất trúng khi quay đều, độc lập.</p>
                </details>
                <p id="top10zSummaryText">
                    Đang tính thống kê Top 10 Z_sum từ dữ liệu lịch sử...
                </p>
                <div class="text-[11px] text-blue-400 font-semibold">
                    Bảng Top 10 tự động cập nhật theo toàn bộ kỳ quay hiện có. Do các kỳ quay độc lập, xác suất trúng Độc đắc của mỗi vé đơn lẻ là 1/3.895.584 (2 vé rời nhau là 2/3.895.584).
                </div>
            </div>
        </div>

        <!-- Top 10 Z Wheel Display Container -->
        <div id="top10zContainer" class="hidden space-y-6">
            <!-- TOP10_DUEL -->
            <div class="bg-brand-card border border-brand-border rounded-2xl p-5 shadow-xl space-y-3">
                <div class="flex flex-col sm:flex-row justify-between sm:items-center gap-2 border-b border-brand-border pb-3">
                    <span class="text-xs font-bold text-gray-400 uppercase tracking-wider">
                        BỂ 10 SỐ TỪ HAI VÉ TOP 10 Z RỜI NHAU:
                    </span>
                    <span id="top10zPoolMetrics" class="text-xs font-semibold text-brand-secondary">--</span>
                </div>
                <div id="top10zPoolBalls" class="flex flex-wrap gap-2 pt-1"></div>
            </div>

            <div id="top10Special" class="bg-brand-card border border-brand-border rounded-2xl p-4 sm:p-5 space-y-2 text-xs text-gray-300">
                <div class="flex flex-wrap items-center gap-3">
                    <label for="top10SpecialMode" class="font-bold text-sm text-brand-accent">Số đặc biệt · 01–12</label>
                    <select id="top10SpecialMode" class="max-w-full rounded-xl border border-brand-border bg-brand-dark px-3 py-2.5 font-semibold text-gray-200">
                        <option value="weighted">Bias mềm W20 + W45 (thử nghiệm)</option>
                        <option value="uniform">Rút đều</option>
                    </select>
                    <button id="top10SpecialRedraw" type="button" class="sm:ml-auto rounded-xl border border-brand-accent px-4 py-2.5 font-bold text-brand-accent hover:bg-brand-dark">Chỉ rút lại 2 số ĐB</button>
                </div>
                <p id="top10SpecialSummary" class="leading-relaxed" role="status"></p>
                <details>
                    <summary class="cursor-pointer font-semibold text-brand-primary">Tỷ lệ chọn từng số trên mỗi vé</summary>
                    <div id="top10SpecialOdds" class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-1.5 mt-3"></div>
                    <p class="mt-2 leading-relaxed">Bias mềm: nhóm ra nhiều hơn trong 20 kỳ nhận trọng số 52%, nhóm kia 48% (hòa: 50/50) trước khi loại cặp trùng. Hai số ĐB có thể cùng nhóm hoặc trùng số chính. Rút lại không đổi 5 số chính mỗi vé và có thể gặp lại số cũ. Đây là tỷ lệ chọn, không phải xác suất trúng.</p>
                </details>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                <!-- Ticket 1 -->
                <div class="bg-brand-card border border-brand-border rounded-2xl p-5 shadow-xl space-y-4">
                    <div class="flex flex-wrap gap-2 justify-between items-center border-b border-brand-border pb-3">
                        <span id="z1Title" class="text-sm font-bold text-brand-primary"></span>
                        <span id="z1Badge" class="px-2.5 py-0.5 rounded-lg text-xs font-bold bg-green-900/40 text-green-300 border border-green-700">Z: --</span>
                    </div>
                    <div id="z1Balls" class="flex items-center gap-1 sm:gap-2"></div>
                    <p id="z1Reason" class="text-xs leading-relaxed text-blue-200"></p>
                    <div class="text-xs space-y-1 text-gray-400 bg-brand-dark p-3 rounded-xl border border-brand-border">
                        <div class="flex justify-between"><span>Tổng 5 số (Z_sum):</span><strong id="z1Sum" class="text-gray-200">--</strong></div>
                        <div class="flex justify-between"><span>Chẵn / Lẻ:</span><span id="z1Parity" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Tổng kỳ chưa xuất hiện:</span><span id="z1SkipSum" class="text-brand-secondary">--</span></div>
                        <div class="flex justify-between"><span>Trùng kỳ trước:</span><span id="z1Repeat" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Bộ lọc mô hình:</span><span id="z1QR" class="text-gray-300">--</span></div>
                    </div>
                    <button id="btnAddTop10ZT1" onclick="addSingleTop10ZTicketToList(0)" class="w-full py-2.5 bg-brand-primary hover:bg-blue-300 active:scale-95 text-gray-900 font-extrabold rounded-xl transition text-xs md:text-sm flex items-center justify-center gap-1.5 shadow">
                        ➕ Thêm Vé 1 Vào List
                    </button>
                </div>

                <!-- Ticket 2 -->
                <div class="bg-brand-card border border-brand-border rounded-2xl p-5 shadow-xl space-y-4">
                    <div class="flex flex-wrap gap-2 justify-between items-center border-b border-brand-border pb-3">
                        <span id="z2Title" class="text-sm font-bold text-brand-primary"></span>
                        <span id="z2Badge" class="px-2.5 py-0.5 rounded-lg text-xs font-bold bg-green-900/40 text-green-300 border border-green-700">Z: --</span>
                    </div>
                    <div id="z2Balls" class="flex items-center gap-1 sm:gap-2"></div>
                    <p id="z2Reason" class="text-xs leading-relaxed text-blue-200"></p>
                    <div class="text-xs space-y-1 text-gray-400 bg-brand-dark p-3 rounded-xl border border-brand-border">
                        <div class="flex justify-between"><span>Tổng 5 số (Z_sum):</span><strong id="z2Sum" class="text-gray-200">--</strong></div>
                        <div class="flex justify-between"><span>Chẵn / Lẻ:</span><span id="z2Parity" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Tổng kỳ chưa xuất hiện:</span><span id="z2SkipSum" class="text-brand-secondary">--</span></div>
                        <div class="flex justify-between"><span>Trùng kỳ trước:</span><span id="z2Repeat" class="text-gray-300">--</span></div>
                        <div class="flex justify-between"><span>Bộ lọc mô hình:</span><span id="z2QR" class="text-gray-300">--</span></div>
                    </div>
                    <button id="btnAddTop10ZT2" onclick="addSingleTop10ZTicketToList(1)" class="w-full py-2.5 bg-brand-primary hover:bg-blue-300 active:scale-95 text-gray-900 font-extrabold rounded-xl transition text-xs md:text-sm flex items-center justify-center gap-1.5 shadow">
                        ➕ Thêm Vé 2 Vào List
                    </button>
                </div>
            </div>

            <div class="flex justify-center">
                <button onclick="copyTop10ZTickets()" class="px-6 py-3 bg-emerald-700 hover:bg-emerald-600 active:scale-95 text-white font-extrabold rounded-xl transition shadow-lg text-sm flex items-center gap-2">
                    📋 Sao Chép 2 Vé Top 10 Z
                </button>
            </div>
        </div>

        <!-- Bottom Table: Top 10 Z_sum & Number of Draws -->
        <div id="top10zTableSection" class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-4">
            <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-2 border-b border-brand-border pb-3">
                <div>
                    <h3 class="text-sm md:text-base font-extrabold text-brand-secondary flex items-center gap-2">
                        📋 Bảng Thống Kê Top 10 Điểm Z_sum (<span id="top10zTotalDrawsLabel">{total_draws}</span> Kỳ)
                    </h3>
                    <p class="text-[11px] text-gray-400 mt-0.5">
                        10 mức Z_sum (tổng 5 số) xuất hiện nhiều nhất trong lịch sử hiện có — làm điều kiện lọc cho 2 vé ở trên.
                    </p>
                </div>
            </div>
            <div class="bg-brand-dark border border-brand-border rounded-xl overflow-x-auto">
                <table class="w-full text-left text-xs md:text-sm">
                    <thead class="bg-brand-border text-gray-300 font-bold">
                        <tr>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Hạng</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Tổng (Sum)</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Z_sum</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Số Kỳ</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Tỷ Lệ (%)</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Đạt Cổng QR75 + 2-3/3-2</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Trung Vị SQS (P25–P75)</th>
                            <th class="p-2.5 md:p-3 whitespace-nowrap">Trung Vị H (P25–P75)</th>
                        </tr>
                    </thead>
                    <tbody id="top10zTableBody" class="divide-y divide-brand-border"></tbody>
                    <tfoot id="top10zTableFoot" class="bg-brand-border/60 font-bold text-gray-200"></tfoot>
                </table>
            </div>
        </div>
    </div>

    <!-- TAB 3: GENERATOR -->
    <div id="tab-gen" class="tab-content hidden space-y-6">
        <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl flex flex-wrap items-center justify-between gap-4">
            <div class="flex items-center gap-3">
                <label class="font-bold text-xs md:text-sm text-gray-300">Số lượng:</label>
                <input id="genCount" type="number" min="1" max="{MAX_SUGGESTIONS}" value="5" class="w-16 p-2 text-center font-bold bg-brand-dark border border-brand-border rounded-lg text-sm">
                <button onclick="handleGenerate()" class="px-5 py-2.5 bg-brand-primary text-gray-900 font-bold rounded-xl hover:bg-blue-300 active:scale-95 transition shadow-lg text-xs md:text-sm">
                    ⚡ Gợi Ý Vé Theo Mô Hình
                </button>
            </div>
            <span class="text-xs text-gray-400 italic">Chỉ nhận bộ 5 số chính đạt cổng QR75 (D²_LT ≤ {QR75_THRESHOLD:.4f}) + |Z| ≤ {MAX_Z_ABS:g} + Chẵn/Lẻ 2-3 hoặc 3-2 (giữ 129.334/324.632 ≈ 39,84% tổ hợp). Không chọn theo tần suất hay độ vắng. Số đặc biệt lấy đều, độc lập trong 1–12 sau khi bộ chính được nhận; mọi vé vẫn có cùng xác suất trúng nếu quay công bằng.</span>
        </div>

        <div id="genResultList" class="space-y-3"></div>
    </div>

    <!-- TAB 4: HISTORY -->
    <div id="tab-history" class="tab-content hidden space-y-4">
        <div class="bg-brand-card border border-brand-border rounded-2xl p-3 md:p-4 shadow-xl space-y-2">
            <div class="flex gap-3">
                <input id="historySearch" oninput="filterHistory()" type="text" placeholder="Tìm theo kỳ (vd: 01080), ngày, điểm Z (vd: +0.38) hoặc gõ top10 / T1..T10..." class="flex-1 p-2.5 md:p-3 bg-brand-dark border border-brand-border rounded-xl focus:outline-none text-xs md:text-sm">
            </div>
            <div class="text-[11px] md:text-xs text-gray-400 px-1 flex flex-wrap items-center justify-between gap-2">
                <span>Chú thích <strong class="text-brand-primary">Điểm Z</strong>: chỉ số chân <strong class="text-amber-300">Z<sub>T1</sub>…Z<sub>T10</sub></strong> đánh dấu kỳ thuộc <strong>Top 10 Z_sum</strong> xuất hiện nhiều nhất (hạng 1 → 10).</span>
                <span class="text-gray-500">Mẹo: gõ <code class="text-amber-300 bg-brand-dark px-1.5 py-0.5 rounded">top10</code> hoặc <code class="text-amber-300 bg-brand-dark px-1.5 py-0.5 rounded">T1</code> để lọc nhanh.</span>
            </div>
        </div>
        <div class="bg-brand-card border border-brand-border rounded-2xl shadow-xl overflow-x-auto max-h-[600px] overflow-y-auto">
            <table class="w-full text-left text-xs md:text-sm">
                <thead class="bg-brand-border text-gray-300 font-bold sticky top-0">
                    <tr>
                        <th class="p-2.5 md:p-3">Kỳ</th>
                        <th class="p-2.5 md:p-3">Ngày</th>
                        <th class="p-2.5 md:p-3">Số 1</th>
                        <th class="p-2.5 md:p-3">Số 2</th>
                        <th class="p-2.5 md:p-3">Số 3</th>
                        <th class="p-2.5 md:p-3">Số 4</th>
                        <th class="p-2.5 md:p-3">Số 5</th>
                        <th class="p-2.5 md:p-3 text-brand-accent">Số ĐB</th>
                        <th class="p-2.5 md:p-3 text-brand-primary whitespace-nowrap">Điểm Z</th>
                    </tr>
                </thead>
                <tbody id="historyTableBody" class="divide-y divide-brand-border"></tbody>
            </table>
        </div>
    </div>

    <!-- TAB 5: STATS -->
    <div id="tab-stats" class="tab-content hidden space-y-6">
        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl">
                <h3 class="text-sm md:text-base font-bold text-brand-primary mb-4">Tần suất 35 số chính (kỳ vọng: 5 × số kỳ / 35)</h3>
                <canvas id="chartBalls" height="180"></canvas>
            </div>
            <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl">
                <h3 class="text-sm md:text-base font-bold text-brand-accent mb-4">Tần suất 12 số đặc biệt (kỳ vọng: số kỳ / 12)</h3>
                <canvas id="chartSpecial" height="180"></canvas>
            </div>
        </div>
    </div>

    <!-- TAB 6: 5 TRỤ CỘT TOÁN HỌC -->
    <div id="tab-qr-theory" class="tab-content hidden space-y-6">
        <div class="bg-brand-card border border-brand-border rounded-2xl p-5 md:p-6 shadow-xl space-y-4">
            <h2 class="text-lg md:text-xl font-extrabold text-brand-primary flex items-center gap-2">
                📐 Mô Hình Thực Nghiệm, QR Lý Thuyết &amp; Xác Suất
            </h2>
            <p class="text-xs md:text-sm text-gray-300 leading-relaxed">
                Bộ số chính gợi ý được chọn theo mô hình hiệu chuẩn từ kỳ 1–{CALIBRATION_LAST_DRAW}; chưa chứng minh lợi thế ngoài mẫu sau kỳ {CALIBRATION_LAST_DRAW}. Mọi vé 5+1 cụ thể vẫn có cùng xác suất trúng 1/3.895.584 nếu kỳ quay công bằng. Lọc theo hình dạng không làm kết quả quay ra dễ đoán hơn.
            </p>

            <div class="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                <div class="bg-brand-dark p-4 rounded-xl border border-brand-border space-y-2">
                    <h4 class="font-bold text-sm text-brand-secondary">1. Cổng lọc QR75 + |Z| ≤ 1.0 + Chẵn/Lẻ 2-3/3-2</h4>
                    <p class="text-xs text-gray-400">
                        Dùng khoảng cách Mahalanobis <strong>lý thuyết (D²_LT)</strong> trên toàn bộ 324.632 tổ hợp đồng xác suất (0 bias lịch sử), lấy vùng bách phân vị 75% (D²_LT ≤ {QR75_THRESHOLD:.4f}), kết hợp tổng |Z| ≤ {MAX_Z_ABS:g} (Tổng 69–111) và tỷ lệ Chẵn/Lẻ cân đối (2L-3C hoặc 3L-2C). Vùng lọc giữ 129.334/324.632 (39,84%) tổ hợp.
                    </p>
                </div>
                <div class="bg-brand-dark p-4 rounded-xl border border-brand-border space-y-2">
                    <h4 class="font-bold text-sm text-brand-secondary">2. Entropy khoảng trống ($H$)</h4>
                    <p class="text-xs text-gray-400">
                        H mô tả độ trải của sáu khoảng giữa 5 số và hai đầu dải 1–35 (tối đa ln 6 ≈ 1,79). Hiện dùng làm chỉ số tham khảo hình thái; mọi bộ số hợp lệ vẫn có cùng xác suất trúng.
                    </p>
                </div>
                <div class="bg-brand-dark p-4 rounded-xl border border-brand-border space-y-2">
                    <h4 class="font-bold text-sm text-brand-secondary">3. Điểm SQS tham khảo</h4>
                    <p class="text-xs text-gray-400">
                        SQS = round(100 × (1 − Fχ²₅(D² thực nghiệm kỳ 1–{CALIBRATION_LAST_DRAW})) × (0,8 + 0,2 × clamp((H−1)/(ln 6−1), 0, 1)), 1). Điểm SQS chỉ mang tính tham khảo độ gần tâm thực nghiệm; cổng chọn vé thực tế dùng bộ lọc QR75 + |Z| ≤ {MAX_Z_ABS:g} + 2L-3C/3L-2C.
                    </p>
                </div>
                <div class="bg-brand-dark p-4 rounded-xl border border-brand-border space-y-2">
                    <h4 class="font-bold text-sm text-brand-secondary">4. Thống kê lịch sử</h4>
                    <p class="text-xs text-gray-400">
                        Tần suất, độ vắng và số trùng với kỳ trước chỉ mô tả kết quả đã xảy ra, không cung cấp lợi thế dự đoán cho kỳ tiếp theo.
                    </p>
                </div>
                <div class="bg-brand-dark p-4 rounded-xl border border-brand-border space-y-2 md:col-span-2">
                    <h4 class="font-bold text-sm text-brand-secondary">5. Bao phủ có điều kiện</h4>
                    <p class="text-xs text-gray-400">
                        Hai vé 5 số chính rời nhau bao phủ 10 số: nếu cả 5 số chính quay ra đều nằm trong bể thì một vé khớp ít nhất 3 số. Xác suất 5 số cùng nằm trong bể cố định chỉ là 252/324632 ≈ 0,0776%. Xác suất vô điều kiện để ít nhất một trong hai vé khớp ≥ 3 số chính là 9002/324632 ≈ 2,773%. Xác suất trúng chính xác 5+1 cho mỗi vé là 1/3.895.584.
                    </p>
                </div>
            </div>
        </div>
    </div>

    <script type="module">
{top10_special}
        bindTop10Special();
    </script>

    <script>
        // In-memory data store
        const BASE_DRAWS = {json.dumps(draws_data, ensure_ascii=False)};
        const MU = {json.dumps(MU)};
        const INV_COV = {json.dumps(INV_COV)};
        const QR75_THRESHOLD = {json.dumps(QR75_THRESHOLD)};
        const Z_SUM_MEAN = {json.dumps(Z_SUM_MEAN)};
        const Z_SUM_STD = {json.dumps(Z_SUM_STD)};
        const MAX_Z_ABS = {json.dumps(MAX_Z_ABS)};
        const ALLOWED_ODDS = {json.dumps(list(ALLOWED_ODDS))};
        const EMPIRICAL_MU = {json.dumps(EMPIRICAL_MU)};
        const EMPIRICAL_INV_COV = {json.dumps(EMPIRICAL_INV_COV)};
        const MIN_SQS = {json.dumps(MIN_SQS)};
        const MIN_ENTROPY = {json.dumps(MIN_ENTROPY)};
        const MAX_SUGGESTIONS = {json.dumps(MAX_SUGGESTIONS)};
        const CALIBRATION_LAST_DRAW = {CALIBRATION_LAST_DRAW};
        let LOCAL_DRAWS = [];
        let DRAWS_DATA = [];
        let EVAL_CONTEXT = null;
        let learnedTop10 = null;
        let blendedTop10 = null;

        function loadLocalStorageDraws() {{
            try {{
                const stored = localStorage.getItem('vietlott_535_custom_draws');
                if (stored) {{
                    LOCAL_DRAWS = JSON.parse(stored);
                }}
            }} catch(e) {{
                console.error("Error loading localStorage draws", e);
                LOCAL_DRAWS = [];
            }}
        }}

        function forceRefreshLatest() {{
            window.location.href = window.location.origin + window.location.pathname + '?v=' + Date.now();
        }}

        function getAllDraws() {{
            const baseMap = new Map();
            BASE_DRAWS.forEach(d => baseMap.set(d.draw_code, d));
            LOCAL_DRAWS.forEach(d => baseMap.set(d.draw_code, d));
            const merged = Array.from(baseMap.values());
            merged.sort((a,b) => b.draw_id - a.draw_id);
            return merged;
        }}

        function computeCurrentSkips(all = DRAWS_DATA) {{
            const skips = {{}};
            for (let i = 1; i <= 35; i++) skips[i] = all.length;
            for (let idx = 0; idx < all.length; idx++) {{
                const d = all[idx];
                [d.num1, d.num2, d.num3, d.num4, d.num5].forEach(num => {{
                    if (skips[num] === all.length) skips[num] = idx;
                }});
            }}
            return skips;
        }}

        function updateAppViews() {{
            DRAWS_DATA = getAllDraws();
            EVAL_CONTEXT = null;
            elasticModel = null;
            learnedTop10 = null;
            blendedTop10 = null;
            const total = DRAWS_DATA.length;
            const latest = DRAWS_DATA[0];

            document.getElementById('headerCount').innerText = total;
            document.getElementById('modalTotalDraws').innerText = total;
            document.getElementById('tabHistoryTitle').innerText = `Lịch Sử (${{total}} Kỳ)`;

            if (latest) {{
                document.getElementById('modalLatestCode').innerText = '#' + latest.draw_code;
                document.getElementById('modalLatestDate').innerText = latest.date;
                const nextId = latest.draw_id + 1;
                document.getElementById('inputNewCode').value = String(nextId).padStart(5, '0');
                const today = new Date();
                const dStr = String(today.getDate()).padStart(2, '0') + '/' + String(today.getMonth()+1).padStart(2, '0') + '/' + today.getFullYear();
                document.getElementById('inputNewDate').value = dStr;
            }}

            renderTop10ZTable();
            CURRENT_TOP10Z_TICKETS = [];
            document.getElementById('top10zContainer').classList.add('hidden');
            if (!document.getElementById('tab-top10-z').classList.contains('hidden')) {{
                handleGenerateTop10ZWheel();
            }}
            renderHistoryTable();
            renderCharts();
        }}


        function gamma(z) {{
            const g = 7;
            const C = [0.99999999999980993, 676.52096812869951, -1259.1392167224028,
                       771.32342877765313, -176.61502916214059, 12.507343278686905,
                       -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
            if (z < 0.5) return Math.PI / (Math.sin(Math.PI * z) * gamma(1 - z));
            z -= 1;
            let base = C[0];
            for (let i = 1; i < g + 2; i++) base += C[i] / (z + i);
            const t = z + g + 0.5;
            return Math.sqrt(2 * Math.PI) * Math.pow(t, (z + 0.5)) * Math.exp(-t) * base;
        }}

        // Regularized lower incomplete gamma P(k/2, x/2) = chi-square CDF.
        function chi2Cdf(x, k) {{
            if (x <= 0) return 0;
            const s = k / 2;
            const z = x / 2;
            const factor = Math.exp(-z + s * Math.log(z) - Math.log(gamma(s)));
            if (z < s + 1) {{
                let term = 1 / s;
                let sum = term;
                for (let n = 1; n < 200; n++) {{
                    term *= z / (s + n);
                    sum += term;
                    if (Math.abs(term) <= Math.abs(sum) * 1e-14) break;
                }}
                return Math.min(1, Math.max(0, factor * sum));
            }}
            let b = z + 1 - s;
            let c = 1e300;
            let d = 1 / b;
            let h = d;
            for (let n = 1; n < 200; n++) {{
                const a = -n * (n - s);
                b += 2;
                d = a * d + b;
                if (Math.abs(d) < 1e-300) d = 1e-300;
                c = b + a / c;
                if (Math.abs(c) < 1e-300) c = 1e-300;
                d = 1 / d;
                const delta = d * c;
                h *= delta;
                if (Math.abs(delta - 1) < 1e-14) break;
            }}
            return Math.min(1, Math.max(0, 1 - factor * h));
        }}

        function distanceSquared(sorted) {{
            const sum = sorted.reduce((a,b) => a + b, 0);
            const odds = sorted.filter(x => x % 2 !== 0).length;
            const highs = sorted.filter(x => x >= 18).length;
            const span = sorted[4] - sorted[0];
            let consecs = 0;
            for (let i = 0; i < 4; i++) if (sorted[i+1] - sorted[i] === 1) consecs++;
            const vec = [sum - MU[0], odds - MU[1], highs - MU[2], span - MU[3], consecs - MU[4]];
            let d2 = 0;
            for (let i = 0; i < 5; i++) {{
                for (let j = 0; j < 5; j++) {{
                    d2 += vec[i] * INV_COV[i][j] * vec[j];
                }}
            }}
            return d2;
        }}

        function scoreMain(sorted) {{
            const sum = sorted.reduce((a,b) => a + b, 0);
            const odds = sorted.filter(x => x % 2 !== 0).length;
            const highs = sorted.filter(x => x >= 18).length;
            const span = sorted[4] - sorted[0];
            let consecs = 0;
            for (let i = 0; i < 4; i++) if (sorted[i+1] - sorted[i] === 1) consecs++;

            const vec = [sum - EMPIRICAL_MU[0], odds - EMPIRICAL_MU[1], highs - EMPIRICAL_MU[2], span - EMPIRICAL_MU[3], consecs - EMPIRICAL_MU[4]];
            let dmSq = 0;
            for (let i = 0; i < 5; i++) {{
                for (let j = 0; j < 5; j++) {{
                    dmSq += vec[i] * EMPIRICAL_INV_COV[i][j] * vec[j];
                }}
            }}
            const pMain = 1.0 - chi2Cdf(dmSq, 5);
            const gaps = [sorted[0], sorted[1]-sorted[0], sorted[2]-sorted[1], sorted[3]-sorted[2], sorted[4]-sorted[3], 36-sorted[4]];
            let entropy = 0;
            for (const g of gaps) {{
                const p = g / 36.0;
                entropy -= p * Math.log(p);
            }}
            const entropyFactor = Math.min(1.0, Math.max(0.0, (entropy - 1.0) / (Math.log(6.0) - 1.0)));
            const sqs = Math.round(1000 * pMain * (0.8 + 0.2 * entropyFactor)) / 10;
            const d2Theo = distanceSquared(sorted);
            const inQr75 = d2Theo <= QR75_THRESHOLD;
            const zSumVal = (sum - Z_SUM_MEAN) / Z_SUM_STD;
            const modelAccepted = inQr75 && Math.abs(zSumVal) <= MAX_Z_ABS && ALLOWED_ODDS.includes(odds);
            return {{ sum, odds, highs, span, consecs, dmSq, d2Theo, inQr75, pMain, entropy, sqs, modelAccepted }};
        }}

        function evaluateCombo(combo, special=null) {{
            const sorted = [...combo].map(Number).sort((a,b) => a - b);
            const {{sum, odds, highs, span, consecs, dmSq, d2Theo, inQr75, pMain, entropy, sqs, modelAccepted}} = scoreMain(sorted);
            const zSum = (sum - Z_SUM_MEAN) / Z_SUM_STD;
            if (!EVAL_CONTEXT) {{
                const latest = DRAWS_DATA[0];
                EVAL_CONTEXT = {{
                    prevSet: latest ? new Set([latest.num1, latest.num2, latest.num3, latest.num4, latest.num5]) : null,
                    skips: computeCurrentSkips()
                }};
            }}
            const repeatCount = EVAL_CONTEXT.prevSet ? sorted.filter(x => EVAL_CONTEXT.prevSet.has(x)).length : 0;
            const repeatStatus = EVAL_CONTEXT.prevSet ? `${{repeatCount}} số trùng` : "Chưa có lịch sử";
            const skipSum = sorted.reduce((acc, x) => acc + EVAL_CONTEXT.skips[x], 0);
            const skipStatus = `${{skipSum}} kỳ (chỉ tham khảo)`;
            const highCount = sorted.filter(x => x >= 32).length;
            const antiStatus = `${{highCount}} số ≥ 32`;

            return {{
                combo: sorted,
                sum,
                zSum: zSum.toFixed(2),
                odds,
                evens: 5 - odds,
                highs,
                lows: 5 - highs,
                span,
                consecs,
                dmSq: dmSq.toFixed(2),
                dmSqRaw: dmSq,
                d2Theo: d2Theo.toFixed(2),
                inQr75,
                pMain: pMain.toFixed(4),
                entropy: entropy.toFixed(3),
                entropyRaw: entropy,
                modelAccepted,
                sqs,
                repeatCount,
                repeatStatus,
                skipSum,
                skipStatus,
                antiStatus,
                special: special ? Number(special) : null
            }};
        }}

        // Toast Helper (Mobile friendly)
        let toastTimeout;
        function showToast(msg, isError=false) {{
            const c = document.getElementById('toastContainer');
            const b = document.getElementById('toastBody');
            const m = document.getElementById('toastMsg');
            m.innerText = msg;
            if (isError) {{
                b.className = 'max-w-md w-full p-4 rounded-xl shadow-2xl border text-sm font-bold flex items-center justify-between gap-3 toast-animate pointer-events-auto bg-red-950/90 border-red-500 text-red-200';
            }} else {{
                b.className = 'max-w-md w-full p-4 rounded-xl shadow-2xl border text-sm font-bold flex items-center justify-between gap-3 toast-animate pointer-events-auto bg-brand-card border-brand-primary text-gray-200';
            }}
            c.classList.remove('hidden');
            clearTimeout(toastTimeout);
            toastTimeout = setTimeout(hideToast, 4000);
        }}
        function hideToast() {{
            document.getElementById('toastContainer').classList.add('hidden');
        }}

        function openUpdateModal() {{
            document.getElementById('updateModal').classList.remove('hidden');
        }}

        function closeUpdateModal() {{
            document.getElementById('updateModal').classList.add('hidden');
        }}

        function showModalNotice(msg, isError=false) {{
            const el = document.getElementById('modalNotice');
            if (!el) return;
            el.innerText = msg;
            el.className = isError 
                ? 'text-xs font-semibold text-center p-2 rounded-lg bg-red-950/80 border border-red-500 text-red-200'
                : 'text-xs font-semibold text-center p-2 rounded-lg bg-green-950/80 border border-green-500 text-green-200';
            el.classList.remove('hidden');
        }}

        function handleBallInput(el, nextId) {{
            if (el.value.length >= 2 && nextId) {{
                const next = document.getElementById(nextId);
                if (next) next.focus();
            }}
        }}

        function handleQuickPaste(raw) {{
            if (!raw) return;
            const nums = raw.match(/\\d+/g);
            if (!nums || nums.length < 5) return;
            const ints = nums.map(n => parseInt(n, 10));
            if (ints.length >= 6) {{
                document.getElementById('inN1').value = ints[0];
                document.getElementById('inN2').value = ints[1];
                document.getElementById('inN3').value = ints[2];
                document.getElementById('inN4').value = ints[3];
                document.getElementById('inN5').value = ints[4];
                document.getElementById('inNS').value = ints[5];
                showModalNotice(`Đã nhận diện: ${{ints.slice(0,5).map(x=>String(x).padStart(2,'0')).join(' ')}} | ĐB ${{String(ints[5]).padStart(2,'0')}}`);
            }} else if (ints.length === 5) {{
                document.getElementById('inN1').value = ints[0];
                document.getElementById('inN2').value = ints[1];
                document.getElementById('inN3').value = ints[2];
                document.getElementById('inN4').value = ints[3];
                document.getElementById('inN5').value = ints[4];
                showModalNotice(`Đã nhận 5 số chính: ${{ints.map(x=>String(x).padStart(2,'0')).join(' ')}}. Vui lòng điền số ĐB.`);
            }}
        }}

        async function syncFromCloud(silent = false) {{
            const btnModal = document.getElementById('btnSyncCloud');
            const spinModal = document.getElementById('syncSpinner');
            const btnHeader = document.getElementById('btnHeaderSync');
            const spinHeader = document.getElementById('headerSyncSpinner');

            if (btnModal) btnModal.disabled = true;
            if (spinModal) spinModal.classList.remove('hidden');
            if (btnHeader) btnHeader.disabled = true;
            if (spinHeader) spinHeader.classList.remove('hidden');

            if (!silent) {{
                showToast("Đang kết nối kho GitHub tải kỳ quay mới...");
                showModalNotice("Đang kiểm tra dữ liệu từ đám mây GitHub...");
            }}

            try {{
                const url = "https://raw.githubusercontent.com/Gentsleo/xstk/main/vietlott_535.json?t=" + Date.now();
                const res = await fetch(url);
                if (!res.ok) throw new Error("HTTP " + res.status);
                const cloudDraws = await res.json();

                if (Array.isArray(cloudDraws) && cloudDraws.length > 0) {{
                    const curMax = DRAWS_DATA.length > 0 ? DRAWS_DATA[0].draw_id : 0;
                    const newOnes = cloudDraws.filter(d => d.draw_id > curMax);
                    if (newOnes.length > 0) {{
                        newOnes.forEach(d => {{
                            LOCAL_DRAWS = LOCAL_DRAWS.filter(ld => ld.draw_code !== d.draw_code);
                            LOCAL_DRAWS.push(d);
                        }});
                        let syncStorageOk = true;
                        try {{
                            localStorage.setItem('vietlott_535_custom_draws', JSON.stringify(LOCAL_DRAWS));
                        }} catch(e) {{
                            syncStorageOk = false;
                            console.warn("localStorage quota/private warning:", e);
                        }}
                        updateAppViews();
                        const successMsg = `🎉 Đã tải thành công ${{newOnes.length}} kỳ mới từ GitHub (đến kỳ #${{cloudDraws[cloudDraws.length-1].draw_code}})!`;
                        showToast(successMsg);
                        if (!silent) {{
                            if (syncStorageOk) {{
                                closeUpdateModal();
                            }} else {{
                                const warnMsg = `⚠️ Đã tải ${{newOnes.length}} kỳ mới cho phiên này, nhưng bộ nhớ điện thoại đang chặn lưu lâu dài (chế độ ẩn danh). Dữ liệu sẽ mất khi đóng tab!`;
                                showToast(warnMsg, true);
                                showModalNotice(warnMsg, true);
                            }}
                        }}
                    }} else {{
                        if (!silent) {{
                            const latestCloud = cloudDraws[cloudDraws.length-1].draw_code;
                            const msg = `Dữ liệu đã là mới nhất (Kỳ #${{latestCloud}}). Không có kỳ mới hơn.`;
                            showToast(msg);
                            showModalNotice(msg);
                        }}
                    }}
                }} else if (!silent) {{
                    showToast("Dữ liệu từ đám mây không hợp lệ.", true);
                    showModalNotice("Dữ liệu từ đám mây không hợp lệ.", true);
                }}
            }} catch(err) {{
                if (!silent) {{
                    const errMsg = "Lỗi đồng bộ đám mây: " + err.message;
                    showToast(errMsg, true);
                    showModalNotice(errMsg, true);
                }}
            }} finally {{
                if (btnModal) btnModal.disabled = false;
                if (spinModal) spinModal.classList.add('hidden');
                if (btnHeader) btnHeader.disabled = false;
                if (spinHeader) spinHeader.classList.add('hidden');
            }}
        }}

        function saveManualDraw() {{
            const code = document.getElementById('inputNewCode').value.trim();
            const date = document.getElementById('inputNewDate').value.trim();
            const n1 = parseInt(document.getElementById('inN1').value, 10);
            const n2 = parseInt(document.getElementById('inN2').value, 10);
            const n3 = parseInt(document.getElementById('inN3').value, 10);
            const n4 = parseInt(document.getElementById('inN4').value, 10);
            const n5 = parseInt(document.getElementById('inN5').value, 10);
            const nS = parseInt(document.getElementById('inNS').value, 10);

            const nums = [n1, n2, n3, n4, n5];
            for (let x of nums) {{
                if (isNaN(x) || x < 1 || x > 35) {{
                    const msg = "5 số chính phải từ 01 đến 35!";
                    showToast(msg, true);
                    showModalNotice(msg, true);
                    return;
                }}
            }}
            if (new Set(nums).size !== 5) {{
                const msg = "5 số chính không được trùng nhau!";
                showToast(msg, true);
                showModalNotice(msg, true);
                return;
            }}
            if (isNaN(nS) || nS < 1 || nS > 12) {{
                const msg = "Số đặc biệt phải từ 01 đến 12!";
                showToast(msg, true);
                showModalNotice(msg, true);
                return;
            }}

            const sortedNums = [...nums].sort((a,b) => a - b);
            const numStr = sortedNums.map(x => String(x).padStart(2,'0')).join(' ') + ' | ' + String(nS).padStart(2,'0');

            const newDraw = {{
                draw_id: parseInt(code, 10) || (DRAWS_DATA.length + 1),
                draw_code: code || String(DRAWS_DATA.length + 1).padStart(5, '0'),
                date: date || "Hôm nay",
                num1: sortedNums[0],
                num2: sortedNums[1],
                num3: sortedNums[2],
                num4: sortedNums[3],
                num5: sortedNums[4],
                special: nS,
                numbers_str: numStr
            }};

            LOCAL_DRAWS = LOCAL_DRAWS.filter(d => d.draw_code !== newDraw.draw_code);
            LOCAL_DRAWS.push(newDraw);
            let storageOk = true;
            try {{
                localStorage.setItem('vietlott_535_custom_draws', JSON.stringify(LOCAL_DRAWS));
            }} catch(e) {{
                storageOk = false;
                console.warn("localStorage quota/private warning:", e);
            }}
            updateAppViews();
            if (storageOk) {{
                showToast(`[✓] Đã lưu kỳ #${{newDraw.draw_code}} vào điện thoại thành công!`);
                closeUpdateModal();
            }} else {{
                const warnMsg = `⚠️ Đã nhận kỳ #${{newDraw.draw_code}} cho phiên này, nhưng bộ nhớ điện thoại (chế độ ẩn danh) đang chặn lưu lâu dài. Sẽ mất khi tải lại trang!`;
                showToast(warnMsg, true);
                showModalNotice(warnMsg, true);
            }}
        }}
        function resetLocalStorageDraws() {{
            if (confirm("Bạn có chắc muốn xóa các kỳ tự nhập/lưu tạm trên máy này?")) {{
                LOCAL_DRAWS = [];
                localStorage.removeItem('vietlott_535_custom_draws');
                updateAppViews();
                showToast("Đã xóa sạch bộ nhớ lưu tạm trên điện thoại.");
                closeUpdateModal();
            }}
        }}

        function switchTab(tabId) {{
            document.querySelectorAll('.tab-content').forEach(el => el.classList.add('hidden'));
            document.querySelectorAll('.tab-btn').forEach(el => {{
                el.classList.remove('border-brand-primary', 'text-brand-primary');
                el.classList.add('border-transparent', 'text-gray-400');
            }});
            document.getElementById(tabId).classList.remove('hidden');
            const btn = document.getElementById('btn-' + tabId.replace('tab-', ''));
            if (btn) {{
                btn.classList.remove('border-transparent', 'text-gray-400');
                btn.classList.add('border-brand-primary', 'text-brand-primary');
            }}
            if (tabId === 'tab-wheel' && !window.hasGeneratedWheel) {{
                window.hasGeneratedWheel = handleGenerateWheel();
            }}
            if (tabId === 'tab-top10-z' && !CURRENT_TOP10Z_TICKETS.length) {{
                handleGenerateTop10ZWheel();
            }}
        }}

        function parseEvalInput(raw) {{
            if (!raw || !raw.trim()) {{
                return {{ ok: false, error: "Vui lòng nhập 12 chữ số (vd: 051920243501) hoặc 5–6 số cách nhau." }};
            }}
            const cleaned = raw.trim().replace(/^v[eé]\\s*\\d+\\s*[:.-]?/i, '').trim();
            const tokens = cleaned.match(/\\d+/g) || [];
            let nums = null;
            let spec = null;

            if (tokens.length === 1 && (tokens[0].length === 12 || tokens[0].length === 10)) {{
                const s = tokens[0];
                const pairs = [];
                for (let i = 0; i < s.length; i += 2) {{
                    pairs.push(parseInt(s.slice(i, i + 2), 10));
                }}
                nums = pairs.slice(0, 5);
                spec = pairs.length === 6 ? pairs[5] : null;
            }} else if (tokens.length === 2 && tokens[0].length === 10 && tokens[1].length <= 2) {{
                const s = tokens[0];
                nums = [];
                for (let i = 0; i < 10; i += 2) {{
                    nums.push(parseInt(s.slice(i, i + 2), 10));
                }}
                spec = parseInt(tokens[1], 10);
            }} else if (tokens.length === 5 || tokens.length === 6) {{
                nums = tokens.slice(0, 5).map(t => parseInt(t, 10));
                spec = tokens.length === 6 ? parseInt(tokens[5], 10) : null;
            }} else {{
                const digitLen = (cleaned.match(/\\d/g) || []).length;
                return {{
                    ok: false,
                    error: `Cần đúng 12 chữ số viết liền (hoặc 10 chữ số không ĐB, hoặc 5–6 số cách nhau). Hiện có ${{digitLen}} chữ số.`
                }};
            }}

            for (const x of nums) {{
                if (!Number.isInteger(x) || x < 1 || x > 35) {{
                    return {{ ok: false, error: `Số chính "${{x}}" không hợp lệ — 5 số chính phải từ 01 đến 35.` }};
                }}
            }}
            if (new Set(nums).size !== 5) {{
                return {{ ok: false, error: "5 số chính không được trùng nhau." }};
            }}
            if (spec !== null && (!Number.isInteger(spec) || spec < 1 || spec > 12)) {{
                return {{ ok: false, error: `Số đặc biệt "${{spec}}" không hợp lệ — phải từ 01 đến 12.` }};
            }}
            return {{ ok: true, nums, spec }};
        }}

        function updateEvalPreview() {{
            const inputEl = document.getElementById('evalRawInput');
            const previewEl = document.getElementById('evalParsePreview');
            if (!inputEl || !previewEl) return;
            const raw = inputEl.value.trim();
            if (!raw) {{
                previewEl.innerHTML = '<span>Hỗ trợ nhập liền <strong>12 chữ số</strong> (5 số chính + ĐB, vd <code>051920243501</code>), <strong>10 chữ số</strong> (chỉ 5 số chính), hoặc tách bằng dấu cách / <code>|</code>.</span>';
                return;
            }}
            const parsed = parseEvalInput(raw);
            if (parsed.ok) {{
                const mainStr = parsed.nums.map(x => String(x).padStart(2, '0')).join(' ');
                const spStr = parsed.spec !== null ? ` <span class="text-brand-accent font-bold">| ĐB: ${{String(parsed.spec).padStart(2, '0')}}</span>` : '';
                previewEl.innerHTML = `<span class="text-emerald-400 font-semibold">✓ Đã nhận diện: <strong class="text-gray-100">${{mainStr}}</strong>${{spStr}}</span>`;
            }} else {{
                previewEl.innerHTML = `<span class="text-amber-400">${{parsed.error}}</span>`;
            }}
        }}

        function clearEvalInput() {{
            const inputEl = document.getElementById('evalRawInput');
            if (inputEl) {{
                inputEl.value = '';
                inputEl.focus();
            }}
            updateEvalPreview();
        }}

        function fillLatest() {{
            if (DRAWS_DATA.length > 0) {{
                const latest = DRAWS_DATA[0];
                const raw12 = [latest.num1, latest.num2, latest.num3, latest.num4, latest.num5, latest.special]
                    .map(x => String(x).padStart(2, '0'))
                    .join('');
                const inputEl = document.getElementById('evalRawInput');
                if (inputEl) inputEl.value = raw12;
                updateEvalPreview();
                handleEvaluate();
            }}
        }}

        function handleEvaluate() {{
            const raw = (document.getElementById('evalRawInput') || {{ value: '' }}).value;
            const parsed = parseEvalInput(raw);
            if (!parsed.ok) {{
                showToast(parsed.error, true);
                updateEvalPreview();
                return;
            }}
            const {{ nums, spec }} = parsed;

            const res = evaluateCombo(nums, spec);
            document.getElementById('evalResultCard').classList.remove('hidden');

            const sqsEl = document.getElementById('resSQS');
            const badgeEl = document.getElementById('resBadge');
            const descEl = document.getElementById('resDesc');

            sqsEl.innerText = res.sqs.toFixed(1) + ' / 100';

            if (res.modelAccepted) {{
                sqsEl.className = 'text-4xl md:text-5xl font-extrabold text-green-400';
                badgeEl.className = 'px-3 py-1 rounded-lg text-xs md:text-sm font-bold uppercase tracking-wider bg-green-900/50 text-green-300 border border-green-700';
                badgeEl.innerText = 'Đạt bộ lọc QR75';
                descEl.innerText = `Đạt QR75 (D²_LT=${{res.d2Theo}} ≤ ${{QR75_THRESHOLD.toFixed(2)}}), |Z| ≤ ${{MAX_Z_ABS}}, Chẵn/Lẻ 2-3/3-2; không tăng xác suất trúng.`;
            }} else {{
                sqsEl.className = 'text-4xl md:text-5xl font-extrabold text-orange-400';
                badgeEl.className = 'px-3 py-1 rounded-lg text-xs md:text-sm font-bold uppercase tracking-wider bg-orange-900/50 text-orange-300 border border-orange-700';
                badgeEl.innerText = 'Không đạt bộ lọc';
                descEl.innerText = `Chưa đạt đủ 3 điều kiện QR75 (D²_LT=${{res.d2Theo}} ≤ ${{QR75_THRESHOLD.toFixed(2)}}) / |Z| ≤ ${{MAX_Z_ABS}} / 2L-3C hoặc 3L-2C; bộ số vẫn hợp lệ và có cùng xác suất trúng.`;
            }}

            const ballsContainer = document.getElementById('resBallsDisplay');
            ballsContainer.innerHTML = '';
            res.combo.forEach(n => {{
                const span = document.createElement('span');
                span.className = 'ball ball-main';
                span.innerText = String(n).padStart(2, '0');
                ballsContainer.appendChild(span);
            }});
            if (res.special) {{
                const sep = document.createElement('span');
                sep.className = 'text-2xl font-bold text-brand-accent px-1';
                sep.innerText = '|';
                ballsContainer.appendChild(sep);
                const sSpan = document.createElement('span');
                sSpan.className = 'ball ball-special';
                sSpan.innerText = String(res.special).padStart(2, '0');
                ballsContainer.appendChild(sSpan);
            }}

            document.getElementById('resSum').innerText = `${{res.sum}} (Z=${{res.zSum}})`;
            document.getElementById('resParity').innerText = `${{res.odds}}L - ${{res.evens}}C`;
            document.getElementById('resDM').innerText = `${{res.d2Theo}} (QR75: ${{res.inQr75 ? 'Đạt' : 'Ngoài'}})`;
            document.getElementById('resEntropy').innerText = `${{res.entropy}} / 1.79`;

            document.getElementById('resRepeat').innerText = res.repeatStatus;
            document.getElementById('resSkipSum').innerText = res.skipStatus;
            document.getElementById('resAntiCluster').innerText = res.antiStatus;
        }}

        // A uniform 32-bit draw is accepted only below the largest multiple of n.
        const RANDOM_UINT32 = new Uint32Array(1);
        function secureBoundedInt(n) {{
            if (!globalThis.crypto || typeof globalThis.crypto.getRandomValues !== 'function') {{
                throw new Error('Trình duyệt không hỗ trợ crypto.getRandomValues; không thể tạo vé an toàn.');
            }}
            const limit = Math.floor(0x100000000 / n) * n;
            do {{
                globalThis.crypto.getRandomValues(RANDOM_UINT32);
            }} while (RANDOM_UINT32[0] >= limit);
            return RANDOM_UINT32[0] % n;
        }}

        // First size entries of a partial Fisher–Yates shuffle are uniform and distinct.
        function sampleDistinct(size, numbers = Array.from({{length: 35}}, (_, i) => i + 1)) {{
            for (let i = 0; i < size; i++) {{
                const j = i + secureBoundedInt(numbers.length - i);
                [numbers[i], numbers[j]] = [numbers[j], numbers[i]];
            }}
            return numbers.slice(0, size);
        }}

        function chooseSpecialBall() {{
            return secureBoundedInt(12) + 1;
        }}

        function chooseDisjointSpecialPair() {{
            const sp1 = secureBoundedInt(12) + 1;
            const sp2 = ((sp1 - 1 + (secureBoundedInt(11) + 1)) % 12) + 1;
            return [sp1, sp2];
        }}
        const MAX_MODEL_ATTEMPTS_PER_TICKET = 5000;
        const MAX_WHEEL_ATTEMPTS = 50000;
        const WHEEL_LIST_STORAGE_KEY = 'vietlott_535_wheel_list';
        let CURRENT_WHEEL_TICKETS = [];
        let CURRENT_TOP10Z_TICKETS = [];
        let TOP10_Z_STATS = [];
        let TOP10_Z_RANK_MAP = new Map();
        let elasticModel = null;
        let WHEEL_SAVED_LIST = [];

        function wheelTicketKey(ticket) {{
            return `${{ticket.nums.join(',')}}|${{ticket.special}}`;
        }}

        function formatSignedZ(zVal) {{
            const num = Number(zVal);
            if (!Number.isFinite(num)) return '--';
            return (num >= 0 ? '+' : '') + num.toFixed(2);
        }}

        function enrichWheelTicket(ticket) {{
            const nums = [...ticket.nums].map(Number).sort((a, b) => a - b);
            const special = Number(ticket.special);
            if (
                ticket.sum !== undefined &&
                ticket.zSum !== undefined &&
                ticket.entropy !== undefined &&
                ticket.sqs !== undefined
            ) {{
                return {{ ...ticket, nums, special }};
            }}
            const ev = evaluateCombo(nums, special);
            return {{
                ...ticket,
                nums,
                special,
                sqs: ev.sqs,
                sum: ev.sum,
                zSum: ev.zSum,
                entropy: ev.entropy
            }};
        }}

        function formatSingleWheelTicketText(ticket, label = 'Vé') {{
            const t = enrichWheelTicket(ticket);
            const fmtNums = t.nums.map(x => String(x).padStart(2, '0')).join(' ');
            return `${{label}}: ${{fmtNums}} | ĐB: ${{String(t.special).padStart(2, '0')}} (Tổng: ${{t.sum}} | Z: ${{formatSignedZ(t.zSum)}} | SQS: ${{Number(t.sqs).toFixed(1)}})`;
        }}

        function loadWheelList() {{
            try {{
                const stored = localStorage.getItem(WHEEL_LIST_STORAGE_KEY);
                if (!stored) {{
                    WHEEL_SAVED_LIST = [];
                    return;
                }}
                const parsed = JSON.parse(stored);
                if (Array.isArray(parsed)) {{
                    WHEEL_SAVED_LIST = parsed
                        .filter(item =>
                            item &&
                            Array.isArray(item.nums) &&
                            item.nums.length === 5 &&
                            Number.isInteger(Number(item.special))
                        )
                        .map(item => enrichWheelTicket(item));
                }} else {{
                    WHEEL_SAVED_LIST = [];
                }}
            }} catch (e) {{
                console.warn("Error loading wheel saved list:", e);
                WHEEL_SAVED_LIST = [];
            }}
        }}

        function saveWheelList() {{
            try {{
                localStorage.setItem(WHEEL_LIST_STORAGE_KEY, JSON.stringify(WHEEL_SAVED_LIST));
                return true;
            }} catch (e) {{
                console.warn("localStorage quota/private warning:", e);
                return false;
            }}
        }}

        function updateAddWheelButtonState() {{
            const configs = [
                {{ id: 'btnAddWheelT1', list: CURRENT_WHEEL_TICKETS, idx: 0, label: '➕ Thêm Vé 1 Vào List' }},
                {{ id: 'btnAddWheelT2', list: CURRENT_WHEEL_TICKETS, idx: 1, label: '➕ Thêm Vé 2 Vào List' }},
                {{ id: 'btnAddTop10ZT1', list: CURRENT_TOP10Z_TICKETS, idx: 0, label: '➕ Thêm Vé 1 Vào List' }},
                {{ id: 'btnAddTop10ZT2', list: CURRENT_TOP10Z_TICKETS, idx: 1, label: '➕ Thêm Vé 2 Vào List' }}
            ];
            configs.forEach(({{ id, list, idx, label }}) => {{
                const btn = document.getElementById(id);
                if (!btn) return;
                const ticket = list[idx];
                if (!ticket) {{
                    btn.disabled = true;
                    btn.innerText = label;
                    return;
                }}
                const key = wheelTicketKey(ticket);
                const exists = WHEEL_SAVED_LIST.some(item => wheelTicketKey(item) === key);
                btn.disabled = false;
                if (exists) {{
                    btn.className = 'w-full py-2.5 bg-slate-700 hover:bg-slate-600 active:scale-95 text-brand-secondary border border-brand-secondary/50 font-extrabold rounded-xl transition text-xs md:text-sm flex items-center justify-center gap-1.5 shadow';
                    btn.innerText = `✓ Đã Thêm Vé ${{idx + 1}} Vào List`;
                }} else {{
                    btn.className = 'w-full py-2.5 bg-brand-primary hover:bg-blue-300 active:scale-95 text-gray-900 font-extrabold rounded-xl transition text-xs md:text-sm flex items-center justify-center gap-1.5 shadow';
                    btn.innerText = label;
                }}
            }});
        }}

        function renderWheelList() {{
            const countEl = document.getElementById('wheelListCount');
            const actionsEl = document.getElementById('wheelListActions');
            const emptyEl = document.getElementById('wheelListEmpty');
            const tableWrapEl = document.getElementById('wheelListTableWrap');
            const tbodyEl = document.getElementById('wheelSavedList');
            if (!countEl || !actionsEl || !emptyEl || !tableWrapEl || !tbodyEl) return;

            countEl.innerText = WHEEL_SAVED_LIST.length;
            if (WHEEL_SAVED_LIST.length === 0) {{
                actionsEl.classList.add('hidden');
                tableWrapEl.classList.add('hidden');
                emptyEl.classList.remove('hidden');
                tbodyEl.replaceChildren();
                updateAddWheelButtonState();
                return;
            }}

            actionsEl.classList.remove('hidden');
            emptyEl.classList.add('hidden');
            tableWrapEl.classList.remove('hidden');

            const fragment = document.createDocumentFragment();

            WHEEL_SAVED_LIST.forEach((rawTicket, idx) => {{
                const t = enrichWheelTicket(rawTicket);
                const tr = document.createElement('tr');
                tr.className = 'hover:bg-brand-border/40 transition';

                const tdIdx = document.createElement('td');
                tdIdx.className = 'p-2.5 md:p-3 font-extrabold text-brand-primary whitespace-nowrap';
                tdIdx.innerText = `#${{String(idx + 1).padStart(2, '0')}}`;

                const tdBalls = document.createElement('td');
                tdBalls.className = 'p-2.5 md:p-3 whitespace-nowrap';
                const ballsWrap = document.createElement('div');
                ballsWrap.className = 'flex items-center gap-1';
                t.nums.forEach(n => {{
                    const b = document.createElement('span');
                    b.className = 'ball ball-main ball-sm';
                    b.innerText = String(n).padStart(2, '0');
                    ballsWrap.appendChild(b);
                }});
                const sep = document.createElement('span');
                sep.className = 'font-bold text-brand-accent px-0.5';
                sep.innerText = '|';
                ballsWrap.appendChild(sep);
                const sp = document.createElement('span');
                sp.className = 'ball ball-special ball-sm';
                sp.innerText = String(t.special).padStart(2, '0');
                ballsWrap.appendChild(sp);
                tdBalls.appendChild(ballsWrap);

                const tdSum = document.createElement('td');
                tdSum.className = 'p-2.5 md:p-3 font-bold text-gray-200 whitespace-nowrap';
                tdSum.innerText = String(t.sum);

                const tdZ = document.createElement('td');
                const zNum = Number(t.zSum);
                const zColor = Math.abs(zNum) <= 1.0 ? 'text-brand-secondary' : (Math.abs(zNum) <= 1.96 ? 'text-blue-300' : 'text-amber-300');
                tdZ.className = `p-2.5 md:p-3 font-extrabold font-mono whitespace-nowrap ${{zColor}}`;
                tdZ.innerText = formatSignedZ(zNum);
                if (t.role) {{
                    const source = document.createElement('div');
                    source.className = 'text-[11px] font-normal text-gray-400';
                    source.textContent = `${{t.role}} · ${{t.tag}}`;
                    source.title = `Khi sinh vé: ${{t.windowLabel}}`;
                    tdZ.appendChild(source);
                }}

                const tdSQS = document.createElement('td');
                tdSQS.className = 'p-2.5 md:p-3 whitespace-nowrap';
                const sqsBadge = document.createElement('span');
                sqsBadge.className = 'px-2 py-0.5 rounded-md font-bold text-xs bg-green-900/40 text-green-300 border border-green-700/60';
                sqsBadge.innerText = Number(t.sqs).toFixed(1);
                tdSQS.appendChild(sqsBadge);

                const tdH = document.createElement('td');
                tdH.className = 'p-2.5 md:p-3 font-mono text-gray-300 whitespace-nowrap';
                tdH.innerText = String(t.entropy);

                const tdAct = document.createElement('td');
                tdAct.className = 'p-2.5 md:p-3 text-right whitespace-nowrap';
                const actWrap = document.createElement('div');
                actWrap.className = 'inline-flex items-center gap-1.5';

                const btnCopy = document.createElement('button');
                btnCopy.className = 'px-2.5 py-1 bg-emerald-800/70 hover:bg-emerald-700 text-emerald-100 rounded-lg text-xs font-bold transition';
                btnCopy.innerText = '📋 Chép';
                btnCopy.onclick = () => copyWheelListItem(idx);

                const btnDel = document.createElement('button');
                btnDel.className = 'px-2.5 py-1 bg-red-900/50 hover:bg-red-800 text-red-200 rounded-lg text-xs font-bold transition';
                btnDel.innerText = '🗑️ Xóa';
                btnDel.onclick = () => removeWheelListItem(idx);

                actWrap.appendChild(btnCopy);
                actWrap.appendChild(btnDel);
                tdAct.appendChild(actWrap);

                tr.appendChild(tdIdx);
                tr.appendChild(tdBalls);
                tr.appendChild(tdSum);
                tr.appendChild(tdZ);
                tr.appendChild(tdSQS);
                tr.appendChild(tdH);
                tr.appendChild(tdAct);
                fragment.appendChild(tr);
            }});

            tbodyEl.replaceChildren(fragment);
            updateAddWheelButtonState();
        }}

        function addSingleWheelTicketToList(ticketIdx) {{
            const ticket = CURRENT_WHEEL_TICKETS[ticketIdx];
            if (!ticket) {{
                showToast("Hãy tạo 2 vé rời nhau trước khi thêm vào danh sách.", true);
                return;
            }}
            const enriched = enrichWheelTicket(ticket);
            const key = wheelTicketKey(enriched);
            if (WHEEL_SAVED_LIST.some(item => wheelTicketKey(item) === key)) {{
                showToast(`Vé ${{ticketIdx + 1}} đã có trong danh sách rồi!`);
                return;
            }}
            const now = new Date();
            const addedAt = `${{String(now.getHours()).padStart(2, '0')}}:${{String(now.getMinutes()).padStart(2, '0')}}`;
            WHEEL_SAVED_LIST.push({{
                id: Date.now(),
                addedAt,
                ...enriched
            }});
            const ok = saveWheelList();
            renderWheelList();
            if (ok) {{
                showToast(`✅ Đã thêm Vé ${{ticketIdx + 1}} vào danh sách (#${{WHEEL_SAVED_LIST.length}} | Z=${{formatSignedZ(enriched.zSum)}})!`);
            }} else {{
                showToast(`⚠️ Đã thêm Vé ${{ticketIdx + 1}} vào danh sách (trình duyệt đang chặn lưu lâu dài).`, true);
            }}
        }}

        function removeWheelListItem(idx) {{
            if (idx < 0 || idx >= WHEEL_SAVED_LIST.length) return;
            WHEEL_SAVED_LIST.splice(idx, 1);
            saveWheelList();
            renderWheelList();
            showToast("Đã xóa vé khỏi danh sách.");
        }}

        function copyWheelListItem(idx) {{
            const ticket = WHEEL_SAVED_LIST[idx];
            if (!ticket) return;
            const text = formatSingleWheelTicketText(ticket, `🎯 Vé #${{idx + 1}}`);
            navigator.clipboard.writeText(text).then(() => {{
                showToast(`📋 Đã sao chép vé #${{idx + 1}}!`);
            }}).catch(() => {{
                prompt("Sao chép vé bên dưới:", text);
            }});
        }}

        function copyWheelList() {{
            if (WHEEL_SAVED_LIST.length === 0) return;
            const header = `🎯 DANH SÁCH ${{WHEEL_SAVED_LIST.length}} VÉ ĐÃ LƯU (Lotto 5/35):`;
            const body = WHEEL_SAVED_LIST.map((t, idx) => formatSingleWheelTicketText(t, `#${{String(idx + 1).padStart(2, '0')}}`)).join('\\n');
            const text = `${{header}}\\n${{body}}`;
            navigator.clipboard.writeText(text).then(() => {{
                showToast(`📋 Đã sao chép toàn bộ ${{WHEEL_SAVED_LIST.length}} vé!`);
            }}).catch(() => {{
                prompt("Sao chép danh sách vé bên dưới:", text);
            }});
        }}

        function clearWheelList() {{
            if (WHEEL_SAVED_LIST.length === 0) return;
            if (WHEEL_SAVED_LIST.length > 1 && !confirm(`Xóa toàn bộ ${{WHEEL_SAVED_LIST.length}} vé khỏi danh sách?`)) return;
            WHEEL_SAVED_LIST = [];
            try {{
                localStorage.removeItem(WHEEL_LIST_STORAGE_KEY);
            }} catch (e) {{}}
            renderWheelList();
            showToast("Đã xóa sạch danh sách vé.");
        }}

        function handleGenerateWheel() {{
            let t1, t2, sp1, sp2;
            try {{
                let accepted = false;
                for (let attempt = 0; attempt < MAX_WHEEL_ATTEMPTS; attempt++) {{
                    const numbers = sampleDistinct(10);
                    const first = numbers.slice(0, 5).sort((a, b) => a - b);
                    const second = numbers.slice(5, 10).sort((a, b) => a - b);
                    if (!scoreMain(first).modelAccepted || !scoreMain(second).modelAccepted) continue;
                    t1 = first;
                    t2 = second;
                    accepted = true;
                    break;
                }}
                if (!accepted) throw new Error(`Không tìm được hai vé rời nhau cùng đạt mô hình sau ${{MAX_WHEEL_ATTEMPTS}} lần thử.`);
                sp1 = chooseSpecialBall();
                sp2 = chooseSpecialBall();
            }} catch (err) {{
                CURRENT_WHEEL_TICKETS = [];
                updateAddWheelButtonState();
                document.getElementById('wheelContainer').classList.add('hidden');
                showToast(err.message, true);
                return false;
            }}
            const r1 = evaluateCombo(t1);
            const r2 = evaluateCombo(t2);
            const bestPool = [...t1, ...t2].sort((a, b) => a - b);

            CURRENT_WHEEL_TICKETS = [
                {{ nums: t1, special: sp1, sqs: r1.sqs, sum: r1.sum, zSum: r1.zSum, entropy: r1.entropy }},
                {{ nums: t2, special: sp2, sqs: r2.sqs, sum: r2.sum, zSum: r2.zSum, entropy: r2.entropy }}
            ];
            updateAddWheelButtonState();

            // Render Wheel UI
            document.getElementById('wheelContainer').classList.remove('hidden');

            const poolBalls = document.getElementById('wheelPoolBalls');
            poolBalls.innerHTML = '';
            bestPool.forEach(n => {{
                const sp = document.createElement('span');
                sp.className = 'ball ball-main ball-sm';
                sp.innerText = String(n).padStart(2, '0');
                poolBalls.appendChild(sp);
            }});

            const poolSkips = bestPool.map(x => EVAL_CONTEXT.skips[x]);
            const meanSkip = (poolSkips.reduce((a,b)=>a+b,0) / 10).toFixed(1);
            document.getElementById('wheelPoolMetrics').innerText = `TB kỳ chưa xuất hiện: ${{meanSkip}} · Chẵn/Lẻ: ${{bestPool.filter(x=>x%2===0).length}}C/${{bestPool.filter(x=>x%2!==0).length}}L (chỉ mô tả)`;

            // Render T1
            const t1Container = document.getElementById('t1Balls');
            t1Container.innerHTML = '';
            t1.forEach(n => {{
                const s = document.createElement('span');
                s.className = 'ball ball-main ball-sm';
                s.innerText = String(n).padStart(2, '0');
                t1Container.appendChild(s);
            }});
            const sep1 = document.createElement('span');
            sep1.className = 'font-bold text-brand-accent px-1';
            sep1.innerText = '|';
            t1Container.appendChild(sep1);
            const s1 = document.createElement('span');
            s1.className = 'ball ball-special ball-sm';
            s1.innerText = String(sp1).padStart(2, '0');
            t1Container.appendChild(s1);

            document.getElementById('t1Badge').innerText = `SQS cấu trúc: ${{r1.sqs.toFixed(1)}}/100`;
            document.getElementById('t1Sum').innerText = `${{r1.sum}} (Z=${{r1.zSum}})`;
            document.getElementById('t1Parity').innerText = `${{r1.odds}}L - ${{r1.evens}}C`;
            document.getElementById('t1SkipSum').innerText = `${{r1.skipSum}} kỳ`;
            document.getElementById('t1Repeat').innerText = `${{r1.repeatCount}} số trùng`;
            document.getElementById('t1QR').innerText = `QR75 (${{r1.d2Theo}}) · H ${{r1.entropy}}`;

            // Render T2
            const t2Container = document.getElementById('t2Balls');
            t2Container.innerHTML = '';
            t2.forEach(n => {{
                const s = document.createElement('span');
                s.className = 'ball ball-main ball-sm';
                s.innerText = String(n).padStart(2, '0');
                t2Container.appendChild(s);
            }});
            const sep2 = document.createElement('span');
            sep2.className = 'font-bold text-brand-accent px-1';
            sep2.innerText = '|';
            t2Container.appendChild(sep2);
            const s2 = document.createElement('span');
            s2.className = 'ball ball-special ball-sm';
            s2.innerText = String(sp2).padStart(2, '0');
            t2Container.appendChild(s2);

            document.getElementById('t2Badge').innerText = `SQS cấu trúc: ${{r2.sqs.toFixed(1)}}/100`;
            document.getElementById('t2Sum').innerText = `${{r2.sum}} (Z=${{r2.zSum}})`;
            document.getElementById('t2Parity').innerText = `${{r2.odds}}L - ${{r2.evens}}C`;
            document.getElementById('t2SkipSum').innerText = `${{r2.skipSum}} kỳ`;
            document.getElementById('t2Repeat').innerText = `${{r2.repeatCount}} số trùng`;
            document.getElementById('t2QR').innerText = `QR75 (${{r2.d2Theo}}) · H ${{r2.entropy}}`;

            showToast("Đã chọn hai bộ chính rời nhau đạt QR75 + |Z|≤1.0 + 2L-3C/3L-2C; số ĐB lấy đều độc lập.");
            return true;
        }}

        function copyWheelTickets() {{
            if (CURRENT_WHEEL_TICKETS.length < 2) return;
            const t1 = CURRENT_WHEEL_TICKETS[0];
            const t2 = CURRENT_WHEEL_TICKETS[1];
            const text = `🎯 HAI VÉ 5+1 (hai bộ chính rời nhau đạt QR75 + |Z|≤1.0 + 2L-3C/3L-2C; không tăng xác suất trúng):\nVé 1: ${{t1.nums.map(x=>String(x).padStart(2,'0')).join(' ')}} | ĐB: ${{String(t1.special).padStart(2,'0')}} (Z: ${{formatSignedZ(t1.zSum)}} | SQS: ${{t1.sqs}})\nVé 2: ${{t2.nums.map(x=>String(x).padStart(2,'0')).join(' ')}} | ĐB: ${{String(t2.special).padStart(2,'0')}} (Z: ${{formatSignedZ(t2.zSum)}} | SQS: ${{t2.sqs}})\nNếu cả 5 số chính quay ra nằm trong bể 10 số thì một vé khớp ≥3 số; xác suất vô điều kiện khớp ≥3 số là 9002/324632.`;
            navigator.clipboard.writeText(text).then(() => {{
                showToast("📋 Đã sao chép 2 vé vào bộ nhớ tạm để mua ngay!");
            }}).catch(() => {{
                prompt("Sao chép 2 vé bên dưới:", text);
            }});
        }}

        function calcQuantiles(sortedArr) {{
            const n = sortedArr.length;
            if (!n) return {{ p25: 0, median: 0, p75: 0 }};
            const mid = Math.floor(n / 2);
            const median = n % 2 === 1 ? sortedArr[mid] : (sortedArr[mid - 1] + sortedArr[mid]) / 2;
            const p25 = sortedArr[Math.floor(n * 0.25)];
            const p75 = sortedArr[Math.min(n - 1, Math.floor(n * 0.75))];
            return {{ p25, median, p75 }};
        }}

        function computeTop10ZStats(draws = DRAWS_DATA) {{
            const map = new Map();
            draws.forEach(d => {{
                const combo = [d.num1, d.num2, d.num3, d.num4, d.num5].map(Number).sort((a, b) => a - b);
                const sum = combo.reduce((a, b) => a + b, 0);
                const scored = scoreMain(combo);
                if (!map.has(sum)) {{
                    map.set(sum, {{
                        sum,
                        zSum: ((sum - Z_SUM_MEAN) / Z_SUM_STD).toFixed(2),
                        count: 0,
                        gateCount: 0,
                        sqsList: [],
                        gateSqsList: [],
                        hList: [],
                        gateHList: []
                    }});
                }}
                const item = map.get(sum);
                item.count += 1;
                item.sqsList.push(scored.sqs);
                item.hList.push(scored.entropy);
                if (scored.modelAccepted) {{
                    item.gateCount += 1;
                    item.gateSqsList.push(scored.sqs);
                    item.gateHList.push(scored.entropy);
                }}
            }});
            const ranked = Array.from(map.values()).sort((a, b) =>
                b.count - a.count || Math.abs(a.sum - Z_SUM_MEAN) - Math.abs(b.sum - Z_SUM_MEAN) || a.sum - b.sum
            );
            return ranked.slice(0, 10).map(item => {{
                item.sqsList.sort((a, b) => a - b);
                item.gateSqsList.sort((a, b) => a - b);
                item.hList.sort((a, b) => a - b);
                item.gateHList.sort((a, b) => a - b);
                const qAll = calcQuantiles(item.sqsList);
                const qGate = calcQuantiles(item.gateSqsList);
                const qH = calcQuantiles(item.hList);
                const qGateH = calcQuantiles(item.gateHList);
                return {{
                    ...item,
                    sqsMedian: qAll.median,
                    sqsP25: qAll.p25,
                    sqsP75: qAll.p75,
                    gateSqsMedian: qGate.median,
                    hMedian: qH.median,
                    hP25: qH.p25,
                    hP75: qH.p75,
                    gateHMedian: qGateH.median
                }};
            }});
        }}

        function renderTop10ZTable() {{
            TOP10_Z_STATS = computeTop10ZStats(DRAWS_DATA);
            TOP10_Z_RANK_MAP = new Map(TOP10_Z_STATS.map((item, idx) => [item.sum, idx + 1]));
            const totalDraws = DRAWS_DATA.length || 1;
            const sumDraws = TOP10_Z_STATS.reduce((acc, x) => acc + x.count, 0);
            const sumGate = TOP10_Z_STATS.reduce((acc, x) => acc + x.gateCount, 0);
            const allTop10Sqs = TOP10_Z_STATS.flatMap(x => x.sqsList).sort((a, b) => a - b);
            const allTop10GateSqs = TOP10_Z_STATS.flatMap(x => x.gateSqsList).sort((a, b) => a - b);
            const allTop10H = TOP10_Z_STATS.flatMap(x => x.hList).sort((a, b) => a - b);
            const allTop10GateH = TOP10_Z_STATS.flatMap(x => x.gateHList).sort((a, b) => a - b);
            const overallQ = calcQuantiles(allTop10Sqs);
            const overallGateQ = calcQuantiles(allTop10GateSqs);
            const overallHQ = calcQuantiles(allTop10H);
            const overallGateHQ = calcQuantiles(allTop10GateH);

            const totalLabel = document.getElementById('top10zTotalDrawsLabel');
            if (totalLabel) totalLabel.innerText = DRAWS_DATA.length;

            const summaryEl = document.getElementById('top10zSummaryText');
            if (summaryEl) {{
                const zList = TOP10_Z_STATS.map(x => `${{formatSignedZ(x.zSum)}} (${{x.sum}})`).join(', ');
                summaryEl.innerHTML = `Top 10 Z_sum hiện chiếm <strong>${{sumDraws}} / ${{DRAWS_DATA.length}} kỳ (${{(sumDraws / totalDraws * 100).toFixed(2)}}%)</strong> — trong đó <strong>${{sumGate}} kỳ (${{(sumGate / totalDraws * 100).toFixed(2)}}%)</strong> đạt cổng QR75 + 2L-3C/3L-2C. Danh sách Z_sum (Tổng): <span class="text-brand-secondary font-semibold">${{zList}}</span>.`;
            }}

            const tbody = document.getElementById('top10zTableBody');
            const tfoot = document.getElementById('top10zTableFoot');
            if (!tbody || !tfoot) return;

            tbody.innerHTML = TOP10_Z_STATS.map((item, idx) => {{
                const zNum = Number(item.zSum);
                const zClass = Math.abs(zNum) <= 0.5
                    ? 'bg-emerald-900/50 text-emerald-300 border-emerald-700/60'
                    : 'bg-blue-900/50 text-blue-300 border-blue-700/60';
                const gateTip = item.gateCount > 0 ? `Trung vị SQS nhóm đạt cổng QR75: ${{item.gateSqsMedian.toFixed(1)}}` : 'Chưa có kỳ đạt cổng';
                const gateHTip = item.gateCount > 0 ? `Trung vị H nhóm đạt cổng QR75: ${{item.gateHMedian.toFixed(3)}}` : 'Chưa có kỳ đạt cổng';
                return `
                    <tr class="hover:bg-brand-border/40 transition">
                        <td class="p-2.5 md:p-3 font-bold text-gray-400">#${{idx + 1}}</td>
                        <td class="p-2.5 md:p-3 font-bold text-gray-200">${{item.sum}}</td>
                        <td class="p-2.5 md:p-3">
                            <span class="px-2 py-0.5 rounded-lg text-xs font-bold border ${{zClass}}">${{formatSignedZ(item.zSum)}}</span>
                        </td>
                        <td class="p-2.5 md:p-3 font-extrabold text-brand-primary">${{item.count}} kỳ</td>
                        <td class="p-2.5 md:p-3 text-gray-300">${{(item.count / totalDraws * 100).toFixed(2)}}%</td>
                        <td class="p-2.5 md:p-3 text-brand-secondary font-semibold">${{item.gateCount}} kỳ</td>
                        <td class="p-2.5 md:p-3 whitespace-nowrap" title="${{gateTip}}">
                            <strong class="text-amber-300">${{item.sqsMedian.toFixed(1)}}</strong>
                            <span class="text-[11px] text-gray-400 ml-1">(${{item.sqsP25.toFixed(1)}}–${{item.sqsP75.toFixed(1)}})</span>
                        </td>
                        <td class="p-2.5 md:p-3 whitespace-nowrap" title="${{gateHTip}}">
                            <strong class="text-cyan-300">${{item.hMedian.toFixed(3)}}</strong>
                            <span class="text-[11px] text-gray-400 ml-1">(${{item.hP25.toFixed(2)}}–${{item.hP75.toFixed(2)}})</span>
                        </td>
                    </tr>
                `;
            }}).join('');

            tfoot.innerHTML = `
                <tr>
                    <td class="p-2.5 md:p-3" colspan="3">Tổng Top 10 Z_sum</td>
                    <td class="p-2.5 md:p-3 text-brand-primary">${{sumDraws}} kỳ</td>
                    <td class="p-2.5 md:p-3">${{(sumDraws / totalDraws * 100).toFixed(2)}}%</td>
                    <td class="p-2.5 md:p-3 text-brand-secondary">${{sumGate}} kỳ (${{(sumGate / totalDraws * 100).toFixed(2)}}%)</td>
                    <td class="p-2.5 md:p-3 whitespace-nowrap" title="Trung vị SQS nhóm đạt cổng QR75: ${{overallGateQ.median.toFixed(1)}}">
                        <strong class="text-amber-300">${{overallQ.median.toFixed(1)}}</strong>
                        <span class="text-[11px] text-gray-400 ml-1">(${{overallQ.p25.toFixed(1)}}–${{overallQ.p75.toFixed(1)}})</span>
                    </td>
                    <td class="p-2.5 md:p-3 whitespace-nowrap" title="Trung vị H nhóm đạt cổng QR75: ${{overallGateHQ.median.toFixed(3)}}">
                        <strong class="text-cyan-300">${{overallHQ.median.toFixed(3)}}</strong>
                        <span class="text-[11px] text-gray-400 ml-1">(${{overallHQ.p25.toFixed(2)}}–${{overallHQ.p75.toFixed(2)}})</span>
                    </td>
                </tr>
            `;
        }}


        function secureUniform01() {{
            if (!globalThis.crypto || typeof globalThis.crypto.getRandomValues !== 'function') {{
                throw new Error('Trình duyệt không hỗ trợ crypto.getRandomValues; không thể tạo vé an toàn.');
            }}
            globalThis.crypto.getRandomValues(RANDOM_UINT32);
            return (RANDOM_UINT32[0] + 0.5) / 4294967296.0;
        }}

        const HALF_SPLITS_126 = (() => {{
            const splits = [];
            for (let b = 1; b < 10; b++) {{
                for (let c = b + 1; c < 10; c++) {{
                    for (let d = c + 1; d < 10; d++) {{
                        for (let e = d + 1; e < 10; e++) {{
                            const h = [0, b, c, d, e];
                            const hSet = new Set(h);
                            const comp = [];
                            for (let k = 0; k < 10; k++) {{
                                if (!hSet.has(k)) comp.push(k);
                            }}
                            splits.push([h, comp]);
                        }}
                    }}
                }}
            }}
            return splits;
        }})();

        function hasConsecutivePair(sorted5) {{
            for (let i = 0; i < 4; i++) {{
                if (sorted5[i + 1] - sorted5[i] === 1) return 1;
            }}
            return 0;
        }}

        function computeElasticWindowModel(windowSize) {{
            const totalN = DRAWS_DATA.length;
            const W = windowSize > 0 ? Math.min(windowSize, totalN) : 0;
            const logProbs = new Float64Array(36);
            const cooc = Array.from({{ length: 36 }}, () => new Float64Array(36));
            const recentSums = new Map();

            if (W === 0 || totalN === 0) {{
                for (let b = 1; b <= 35; b++) logProbs[b] = -Math.log(35);
                return {{ W: 0, logProbs, cooc, recentSums }};
            }}

            const cW = new Float64Array(36);
            const cAll = new Float64Array(36);
            const skips = new Float64Array(36).fill(totalN);
            let consecInW = 0;

            for (let idx = 0; idx < totalN; idx++) {{
                const d = DRAWS_DATA[idx];
                const arr = [Number(d.num1), Number(d.num2), Number(d.num3), Number(d.num4), Number(d.num5)].sort((x, y) => x - y);
                for (let i = 0; i < 5; i++) {{
                    const b = arr[i];
                    cAll[b] += 1;
                    if (skips[b] === totalN) skips[b] = idx;
                    if (idx < W) {{
                        cW[b] += 1;
                        for (let j = i + 1; j < 5; j++) {{
                            cooc[b][arr[j]] += 1;
                            cooc[arr[j]][b] += 1;
                        }}
                    }}
                }}
                if (idx < W) {{
                    const sum = arr.reduce((a, b) => a + b, 0);
                    recentSums.set(sum, (recentSums.get(sum) || 0) + 1);
                    if (hasConsecutivePair(arr)) consecInW += 1;
                }}
            }}

            const neigh = new Float64Array(36);
            [[0, 1.0], [1, 0.5]].forEach(([lag, wt]) => {{
                if (lag < totalN) {{
                    const d = DRAWS_DATA[lag];
                    [d.num1, d.num2, d.num3, d.num4, d.num5].map(Number).forEach(b => {{
                        neigh[b] += 0.5 * wt;
                        if (b > 1) neigh[b - 1] += 1.0 * wt;
                        if (b < 35) neigh[b + 1] += 1.0 * wt;
                    }});
                }}
            }});

            let nMean = 0;
            for (let b = 1; b <= 35; b++) nMean += neigh[b];
            nMean /= 35.0;
            let nVar = 0;
            for (let b = 1; b <= 35; b++) nVar += (neigh[b] - nMean) * (neigh[b] - nMean);
            const nStd = Math.sqrt(nVar / 35.0) + 1e-8;

            const denomW = Math.sqrt(Math.max(1.0, W * (1.0 / 7.0) * (6.0 / 7.0)));
            const denomAll = Math.sqrt(Math.max(1.0, totalN * (1.0 / 7.0) * (6.0 / 7.0)));

            const logits = new Float64Array(36);
            let maxLogit = -1e9;
            let activeCount = 0;
            for (let b = 1; b <= 35; b++) {{
                if (cW[b] > 0) activeCount += 1;
                const zW = (cW[b] - W / 7.0) / denomW;
                const zAll = (cAll[b] - totalN / 7.0) / denomAll;
                const neighZ = (neigh[b] - nMean) / nStd;
                const skipZ = Math.max(-1.2, Math.min(1.8, (skips[b] - 6.0) / 6.0));
                const lg = 0.22 * zW + 0.14 * zAll + 0.16 * neighZ + 0.14 * skipZ;
                logits[b] = lg;
                if (lg > maxLogit) maxLogit = lg;
            }}

            let sumExp = 0;
            const weights = [];
            for (let b = 1; b <= 35; b++) {{
                const w = Math.exp(logits[b] - maxLogit);
                sumExp += w;
                weights.push({{ ball: b, w, countW: cW[b] }});
            }}
            for (let b = 1; b <= 35; b++) {{
                logProbs[b] = (logits[b] - maxLogit) - Math.log(sumExp);
            }}
            weights.sort((a, b) => b.w - a.w);
            const topBalls = weights.slice(0, 8).map(x => `${{String(x.ball).padStart(2, '0')}}(${{x.countW}})` );
            return {{ W, logProbs, cooc, recentSums, activeCount, consecInW, topBalls }};
        }}

        function sampleWeightedPool10(logProbs) {{
            // Gumbel-top-10 weighted sampling without replacement (100% full support > 0 for all 35 balls!)
            const keys = [];
            for (let b = 1; b <= 35; b++) {{
                const u = secureUniform01();
                const gumbel = -Math.log(-Math.log(u));
                keys.push({{ b, k: logProbs[b] + gumbel }});
            }}
            keys.sort((x, y) => y.k - x.k);
            const pool = keys.slice(0, 10).map(x => x.b).sort((x, y) => x - y);
            return pool;
        }}

        function eligibleTop10Sums(stats) {{
            return stats.filter(x => Math.abs((x.sum - Z_SUM_MEAN) / Z_SUM_STD) <= MAX_Z_ABS);
        }}

        function sampleElasticBipolarTop10ZPair(model, eligible) {{
            const negSums = new Set();
            const posSums = new Set();
            for (const {{sum}} of eligible) {{
                (sum < Z_SUM_MEAN ? negSums : posSums).add(sum);
            }}
            // Only use same-side splits when the gate leaves a single side.
            const bipolar = negSums.size > 0 && posSums.size > 0;
            const left = negSums.size ? negSums : posSums;
            const right = posSums.size ? posSums : negSums;
            const poolSums = new Set();
            for (const a of left) for (const b of right) poolSums.add(a + b);
            if (!poolSums.size) return null;

            for (let attempt = 0; attempt < MAX_WHEEL_ATTEMPTS; attempt++) {{
                const pool = sampleWeightedPool10(model.logProbs);
                let poolSum = 0, poolOdds = 0, zoneMask = 0;
                for (const x of pool) {{
                    poolSum += x;
                    poolOdds += x & 1;
                    zoneMask |= 1 << Math.floor((x - 1) / 7);
                }}
                if (!poolSums.has(poolSum) || poolOdds < 4 || poolOdds > 6) continue;
                let zoneCount = 0;
                for (let mask = zoneMask; mask; mask &= mask - 1) zoneCount++;
                if (zoneCount < 4 && secureUniform01() > 0.35) continue;

                const candidates = [];
                let totalWeight = 0;
                for (const [h, c] of HALF_SPLITS_126) {{
                    const s1 = pool[h[0]] + pool[h[1]] + pool[h[2]] + pool[h[3]] + pool[h[4]];
                    const s2 = poolSum - s1;
                    const forward = left.has(s1) && right.has(s2);
                    if (!forward && !(left.has(s2) && right.has(s1))) continue;
                    const t1 = (forward ? h : c).map(i => pool[i]);
                    if (!scoreMain(t1).modelAccepted) continue;
                    const t2 = (forward ? c : h).map(i => pool[i]);
                    if (!scoreMain(t2).modelAccepted) continue;
                    let coScore = 0;
                    if (model.W) {{
                        for (let i = 0; i < 5; i++) {{
                            for (let j = i + 1; j < 5; j++) {{
                                coScore += model.cooc[t1[i]][t1[j]] + model.cooc[t2[i]][t2[j]];
                            }}
                        }}
                    }}
                    const adjacent = hasConsecutivePair(t1) + hasConsecutivePair(t2);
                    totalWeight += Math.exp(0.08 * adjacent + 0.12 * coScore);
                    candidates.push({{ t1, t2, bipolar, cumulative: totalWeight }});
                }}
                if (candidates.length === 1) return candidates[0];
                if (candidates.length) {{
                    const r = secureUniform01() * totalWeight;
                    return candidates.find(c => r < c.cumulative);
                }}
            }}
            return null;
        }}

        function top10ShapeWeight(score, stats) {{
            // A collapsed IQR carries no useful scale. Never veto an outlier.
            const distance = (x, median, lo, hi) => hi > lo ? (x - median) / (hi - lo) : 0;
            const s = distance(score.sqs, stats.sqsMedian, stats.sqsP25, stats.sqsP75);
            const h = distance(score.entropy, stats.hMedian, stats.hP25, stats.hP75);
            return 0.25 + 0.75 / (1 + s * s + h * h);
        }}

        // Z[i,k,s] is the total product weight of k-subsets of available[i:] summing to s.
        // Conditioning before sampling avoids biasing whichever ball completes the sum.
        function weightedSumSampler(available, target, logProbs) {{
            const width = target + 1;
            const stride = 6 * width;
            const z = new Float64Array((available.length + 1) * stride);
            const weights = available.map(b => Math.exp(logProbs[b]));
            z[available.length * stride] = 1;
            for (let i = available.length - 1; i >= 0; i--) {{
                const b = available[i];
                z[i * stride] = 1;
                for (let k = 1; k <= Math.min(5, available.length - i); k++) {{
                    const row = i * stride + k * width;
                    for (let s = k * b; s <= target; s++) {{
                        z[row + s] = z[row + stride + s] + weights[i] * z[row + stride - width + s - b];
                    }}
                }}
            }}
            if (!z[5 * width + target]) return null;
            return () => {{
                const nums = [];
                let s = target;
                for (let i = 0, k = 5; k > 0; i++) {{
                    const row = i * stride + k * width + s;
                    const skip = z[row + stride];
                    if (!skip || (skip < z[row] && secureUniform01() * z[row] >= skip)) {{
                        nums.push(available[i]);
                        s -= available[i];
                        k--;
                    }}
                }}
                return nums;
            }};
        }}

        function samplePriorityTicket(stats, fixed, logProbs) {{
            const available = [];
            for (let n = 1; n <= 35; n++) if (!fixed.includes(n)) available.push(n);
            const sample = logProbs && weightedSumSampler(available, stats.sum, logProbs);
            if (logProbs && !sample) return null;
            for (let attempt = 0; attempt < MAX_MODEL_ATTEMPTS_PER_TICKET; attempt++) {{
                const nums = sample ? sample() : sampleDistinct(4, available);
                if (!sample) {{
                    // Under v2.9 each feasible 5-set has five equiprobable omissions.
                    const last = stats.sum - nums[0] - nums[1] - nums[2] - nums[3];
                    if (last < 1 || last > 35 || fixed.includes(last) || nums.includes(last)) continue;
                    nums.push(last);
                    nums.sort((a, b) => a - b);
                }}
                const score = scoreMain(nums);
                if (score.modelAccepted && secureUniform01() < top10ShapeWeight(score, stats)) return nums;
            }}
            return null;
        }}

        {top10_adaptive}

        function top10SumWeight(item, model) {{
            return item.count + (model.recentSums.get(item.sum) || 0);
        }}

        function fixedTop10Ticket(original, sum) {{
            return original.bipolar && sum >= Z_SUM_MEAN ? original.t1 : original.t2;
        }}

        function prioritizeTop10Pair(original, eligible, model, mode = 'mixed') {{
            // Select the sum first, not the best of many pools. Keep the opposite
            // original ticket unchanged, so every eligible rank can be targeted.
            let r = secureBoundedInt(eligible.reduce((total, item) => total + top10SumWeight(item, model), 0));
            const target = eligible.find(item => (r -= top10SumWeight(item, model)) < 0);
            const fixed = fixedTop10Ticket(original, target.sum);
            if (mode === 'adaptive' || mode === 'hard') {{
                if (!learnedTop10) learnedTop10 = replayTop10(DRAWS_DATA);
                const choice = adaptiveTop10Ticket(target, fixed, learnedTop10.experts, mode === 'hard');
                return {{ t1: choice.nums, t2: fixed, bipolar: original.bipolar, target, candidates: choice.count }};
            }}
            let logits = mode === 'bias' && model.W ? model.logProbs : null;
            if (mode === 'blend') {{
                if (!blendedTop10) blendedTop10 = top10Blend(computeElasticWindowModel(10), model);
                logits = blendedTop10;
            }}
            const priority = samplePriorityTicket(target, fixed, logits);
            if (!priority) throw new Error(`Không tìm được vé ưu tiên tổng ${{target.sum}} rời vé gốc. Hãy thử lại.`);
            return {{ t1: priority, t2: fixed, bipolar: original.bipolar, target }};
        }}

        function showTop10Learning() {{
            const {{ experts, recentCount, logGain }} = learnedTop10;
            const next = DRAWS_DATA[0].draw_id + 1;
            document.getElementById('top10zLearnerStatus').textContent =
                `Thử nghiệm cho kỳ #${{next}} · Điểm log cộng dồn ${{recentCount}} kỳ gần nhất: ${{logGain > 0 ? '+' : ''}}${{logGain.toFixed(3)}}`;
            const items = experts.map((expert, i) => {{
                const chip = document.createElement('span');
                chip.className = 'rounded-md border border-brand-border px-2 py-1 text-blue-200';
                chip.textContent = `${{TOP10_EXPERT_NAMES[i]}} · ${{(100 * expert.share).toFixed(1)}}%`;
                return chip;
            }});
            document.getElementById('top10zShares').replaceChildren(...items);
            document.getElementById('top10zLearning').classList.remove('hidden');
        }}

        function handleGenerateTop10ZWheel() {{
            const mode = document.getElementById('top10zMode').value;
            const learning = mode === 'adaptive' || mode === 'hard';
            const pairedWindows = learning || mode === 'blend';
            const select = document.getElementById('top10zWindowSelect');
            select.classList.toggle('hidden', pairedWindows);
            document.getElementById('top10zPoolWindow').classList.toggle('hidden', !pairedWindows);
            document.getElementById('top10zLearning').classList.add('hidden');
            const windowSize = pairedWindows ? 20 : Number(select.value);
            const mixed = mode !== 'original';
            const bias = mode === 'bias' && windowSize > 0;
            const summary = document.getElementById('top10zElasticSummary');
            if (!elasticModel || elasticModel.W !== Math.min(windowSize, DRAWS_DATA.length)) {{
                elasticModel = computeElasticWindowModel(windowSize);
            }}
            const model = elasticModel;
            const eligible = eligibleTop10Sums(TOP10_Z_STATS);
            let pair, sp1, sp2;
            try {{
                const original = sampleElasticBipolarTop10ZPair(model, eligible);
                if (!original) throw new Error('Không tìm được cặp Top 10 Z rời nhau đạt cổng với dữ liệu hiện tại.');
                pair = mixed ? prioritizeTop10Pair(original, eligible, model, mode) : original;
                [sp1, sp2] = chooseDisjointSpecialPair();
            }} catch (err) {{
                CURRENT_TOP10Z_TICKETS = [];
                updateAddWheelButtonState();
                document.getElementById('top10zContainer').classList.add('hidden');
                summary.textContent = err.message;
                showToast(err.message, true);
                return false;
            }}
            const {{ t1, t2, target }} = pair;
            if (learning) showTop10Learning();
            const r1 = evaluateCombo(t1);
            const r2 = evaluateCombo(t2);
            const bestPool = [...t1, ...t2].sort((a, b) => a - b);
            const poolSum = r1.sum + r2.sum;
            const windowLabel = model.W ? `${{model.W}} kỳ gần nhất` : 'Tắt trọng số gần đây';
            const sideLabel = pair.bipolar ? 'G− / G+' : 'Cùng phía vì chỉ một phía có tổng hợp lệ';
            summary.textContent = model.W
                ? `${{windowLabel}}: ${{model.activeCount}}/35 số đã xuất hiện · ${{model.consecInW}}/${{model.W}} kỳ có cặp liền nhau. Trọng số cao nhất (số lần ra): ${{model.topBalls.join(', ')}}.`
                : 'Bể gốc rút đều 35 số trước khi lọc. Không cộng thêm lượt gần đây cho các tổng Top 10.';

            const makeTicket = (nums, special, r, role) => ({{
                nums, special, role, windowLabel, sqs: r.sqs, sum: r.sum, zSum: r.zSum, entropy: r.entropy,
                tag: `${{r.sum < Z_SUM_MEAN ? 'G−' : 'G+'}} · T${{TOP10_Z_RANK_MAP.get(r.sum)}}`
            }});
            const roles = {{ blend: 'Phối W10/W20', adaptive: 'Tự học · chọn mềm', hard: 'Tự học · tối đa ≥3', original: 'Gốc v2.8' }};
            const role = roles[mode] || (bias ? 'Bias bóng theo W' : 'Ưu tiên Top 10');
            CURRENT_TOP10Z_TICKETS = [
                makeTicket(t1, sp1, r1, role),
                makeTicket(t2, sp2, r2, 'Gốc v2.8')
            ];
            updateAddWheelButtonState();
            document.getElementById('top10zContainer').classList.remove('hidden');

            const poolBalls = document.getElementById('top10zPoolBalls');
            poolBalls.innerHTML = '';
            bestPool.forEach(n => {{
                const sp = document.createElement('span');
                sp.className = 'ball ball-main ball-sm';
                sp.innerText = String(n).padStart(2, '0');
                poolBalls.appendChild(sp);
            }});

            const poolSkips = bestPool.map(x => EVAL_CONTEXT.skips[x]);
            const meanSkip = (poolSkips.reduce((a,b)=>a+b,0) / 10).toFixed(1);
            const consecTag = (hasConsecutivePair(t1) || hasConsecutivePair(t2)) ? ' · Có cặp liền nhau' : '';
            document.getElementById('top10zPoolMetrics').innerText = `${{sideLabel}} · Tổng: ${{poolSum}} · ${{r1.evens + r2.evens}}C/${{r1.odds + r2.odds}}L · TB vắng: ${{meanSkip}}${{consecTag}}`;

            const renderTicketCard = (ticket, r, index) => {{
                const {{ nums, special: sp, tag, role }} = ticket;
                const prefix = 'z' + index;
                document.getElementById(prefix + 'Title').textContent = `Vé ${{index}} · ${{role}}`;
                let reason = `Giữ nguyên từ cặp gốc, xét 126 cách chia bể 10 số · ${{windowLabel}}.`;
                if (index === 1 && target) {{
                    reason = `Tổng ${{target.sum}}: ${{target.count}} kỳ + ${{model.recentSums.get(target.sum) || 0}} lượt cộng thêm. `;
                    if (learning) {{
                        reason += `${{mode === 'hard' ? 'Điểm khớp ≥3 cao nhất' : 'Rút theo điểm khớp ≥3 và SQS/H'}} trong ${{pair.candidates}} bộ hợp lệ cùng tổng, rời Vé 2.`;
                    }} else {{
                        reason += `Trung vị nhóm: SQS ${{target.sqsMedian.toFixed(1)}} · H ${{target.hMedian.toFixed(3)}}.`;
                        if (bias) reason += ` Thử nghiệm: nhân thêm trọng số 5 bóng (W${{model.W}}).`;
                        if (mode === 'blend') reason += ' Trọng số bóng phối đều W10 và W20 trên thang log.';
                    }}
                }}
                document.getElementById(prefix + 'Reason').textContent = reason;
                const ctn = document.getElementById(prefix + 'Balls');
                ctn.innerHTML = '';
                nums.forEach(n => {{
                    const s = document.createElement('span');
                    s.className = 'ball ball-main ball-sm';
                    s.innerText = String(n).padStart(2, '0');
                    ctn.appendChild(s);
                }});
                const sep = document.createElement('span');
                sep.className = 'font-bold text-brand-accent px-1';
                sep.innerText = '|';
                ctn.appendChild(sep);
                const sSp = document.createElement('span');
                sSp.className = 'ball ball-special ball-sm';
                sSp.innerText = String(sp).padStart(2, '0');
                ctn.appendChild(sSp);

                document.getElementById(prefix + 'Badge').innerText = `${{tag}} · Z=${{formatSignedZ(r.zSum)}}`;
                document.getElementById(prefix + 'Sum').innerText = `${{r.sum}} (Z=${{formatSignedZ(r.zSum)}})`;
                document.getElementById(prefix + 'Parity').innerText = `${{r.odds}}L - ${{r.evens}}C`;
                document.getElementById(prefix + 'SkipSum').innerText = `${{r.skipSum}} kỳ`;
                document.getElementById(prefix + 'Repeat').innerText = `${{r.repeatCount}} số trùng`;
                document.getElementById(prefix + 'QR').innerText = `D² ${{r.d2Theo}} · SQS ${{r.sqs.toFixed(1)}} · H ${{r.entropy}}`;
            }};

            renderTicketCard(CURRENT_TOP10Z_TICKETS[0], r1, 1);
            renderTicketCard(CURRENT_TOP10Z_TICKETS[1], r2, 2);
            showToast(`Đã tạo hai vé Top 10 Z · ${{sideLabel}} · ĐB khác nhau.`);
            return true;
        }}

        function addSingleTop10ZTicketToList(ticketIdx) {{
            const ticket = CURRENT_TOP10Z_TICKETS[ticketIdx];
            if (!ticket) {{
                showToast("Hãy tạo 2 vé Top 10 Z trước khi thêm vào danh sách.", true);
                return;
            }}
            const enriched = enrichWheelTicket(ticket);
            const key = wheelTicketKey(enriched);
            if (WHEEL_SAVED_LIST.some(item => wheelTicketKey(item) === key)) {{
                showToast(`Vé ${{ticketIdx + 1}} (Top 10 Z) đã có trong danh sách rồi!`);
                return;
            }}
            const now = new Date();
            const addedAt = `${{String(now.getHours()).padStart(2, '0')}}:${{String(now.getMinutes()).padStart(2, '0')}}`;
            WHEEL_SAVED_LIST.push({{
                id: Date.now(),
                addedAt,
                ...enriched
            }});
            const ok = saveWheelList();
            renderWheelList();
            if (ok) {{
                showToast(`✅ Đã thêm Vé ${{ticketIdx + 1}} (Top 10 Z) vào danh sách (#${{WHEEL_SAVED_LIST.length}} | Z=${{formatSignedZ(enriched.zSum)}})!`);
            }} else {{
                showToast(`⚠️ Đã thêm Vé ${{ticketIdx + 1}} vào danh sách (trình duyệt đang chặn lưu lâu dài).`, true);
            }}
        }}

        function copyTop10ZTickets() {{
            if (CURRENT_TOP10Z_TICKETS.length < 2) return;
            const lines = CURRENT_TOP10Z_TICKETS.map((ticket, i) =>
                formatSingleWheelTicketText(ticket, `Vé ${{i+1}} (${{ticket.role}} · ${{ticket.tag}})`) + ` · H: ${{ticket.entropy}}`
            );
            const text = [`HAI VÉ TOP 10 Z · ${{CURRENT_TOP10Z_TICKETS[0].windowLabel}}`, ...lines,
                'Hai vé rời nhau, ĐB khác nhau. Xác suất ít nhất một vé khớp ≥ 3 số chính: 9.002/324.632 (≈ 2,773%).'
            ].join('\\n');
            if (!navigator.clipboard) return prompt('Sao chép 2 vé bên dưới:', text);
            navigator.clipboard.writeText(text).then(() => {{
                showToast("Đã sao chép 2 vé Top 10 Z.");
            }}).catch(() => {{
                prompt("Sao chép 2 vé bên dưới:", text);
            }});
        }}

        function handleGenerate() {{
            const count = Math.min(MAX_SUGGESTIONS, Math.max(1, parseInt(document.getElementById('genCount').value, 10) || 5));
            const container = document.getElementById('genResultList');
            const tickets = [];
            const seen = new Set();
            try {{
                for (let attempt = 0; tickets.length < count && attempt < count * MAX_MODEL_ATTEMPTS_PER_TICKET; attempt++) {{
                    const combo = sampleDistinct(5).sort((a, b) => a - b);
                    const key = combo.join(',');
                    if (seen.has(key) || !scoreMain(combo).modelAccepted) continue;
                    seen.add(key);
                    tickets.push({{ combo, special: chooseSpecialBall() }});
                }}
                if (tickets.length !== count) throw new Error(`Không tìm đủ ${{count}} vé đạt mô hình sau ${{count * MAX_MODEL_ATTEMPTS_PER_TICKET}} lần thử.`);
            }} catch (err) {{
                container.replaceChildren();
                showToast(err.message, true);
                return;
            }}
            const found = tickets.map(ticket => evaluateCombo(ticket.combo, ticket.special));
            const fragment = document.createDocumentFragment();

            found.forEach((r, idx) => {{
                const item = document.createElement('div');
                item.className = 'bg-brand-card border border-brand-border rounded-xl p-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-3 shadow-md';
                item.innerHTML = `
                    <div class="flex items-center gap-3">
                        <span class="text-xs font-bold text-gray-500">#${{String(idx+1).padStart(2,'0')}}</span>
                        <div class="flex flex-wrap items-center gap-1.5">
                            ${{r.combo.map(n => `<span class="ball ball-main ball-sm">${{String(n).padStart(2,'0')}}</span>`).join('')}}
                            <span class="font-bold text-brand-accent px-1">|</span>
                            <span class="ball ball-special ball-sm">${{String(r.special).padStart(2,'0')}}</span>
                        </div>
                    </div>
                    <div class="flex flex-wrap items-center gap-4 text-xs text-gray-400">
                        <span>Tổng: <strong class="text-gray-200">${{r.sum}}</strong></span>
                        <span>${{r.odds}}L - ${{r.evens}}C</span>
                        <span>Kỳ chưa xuất hiện (tham khảo): <strong class="text-brand-secondary">${{r.skipSum}}</strong></span>
                        <span class="px-2.5 py-1 rounded-lg font-bold bg-green-900/40 text-green-400 border border-green-700/50">QR75: ${{r.d2Theo}} · Z=${{r.zSum}}</span>
                        <span class="px-2.5 py-1 rounded-lg font-bold bg-blue-900/40 text-blue-300 border border-blue-700/50">SQS ${{r.sqs.toFixed(1)}} · H ${{r.entropy}}</span>
                    </div>
                `;
                fragment.appendChild(item);
            }});
            container.replaceChildren(fragment);
            showToast(`Đã chọn ${{found.length}} vé đạt QR75 + |Z|≤1.0 + 2L-3C/3L-2C; số ĐB đều độc lập, không tăng xác suất trúng.`);
        }}

        function renderHistoryTable() {{
            const tbody = document.getElementById('historyTableBody');
            tbody.innerHTML = DRAWS_DATA.map(d => {{
                const sum = Number(d.num1) + Number(d.num2) + Number(d.num3) + Number(d.num4) + Number(d.num5);
                const zVal = (sum - Z_SUM_MEAN) / Z_SUM_STD;
                const zText = formatSignedZ(zVal);
                const zAbs = Math.abs(zVal);
                const topRank = TOP10_Z_RANK_MAP.get(sum) || null;
                const zBaseClass = zAbs <= 1.0
                    ? 'bg-emerald-900/50 text-emerald-300 border-emerald-700/60'
                    : (zAbs <= 1.5
                        ? 'bg-amber-900/50 text-amber-300 border-amber-700/60'
                        : 'bg-rose-900/50 text-rose-300 border-rose-700/60');
                const zClass = topRank ? `${{zBaseClass}} ring-1 ring-amber-400/50` : zBaseClass;
                const topSubHtml = topRank
                    ? `<sub class="ml-0.5 text-[10px] font-extrabold text-amber-300">T${{topRank}}</sub>`
                    : '';
                const zTitle = topRank
                    ? `Tổng 5 số = ${{sum}} · Hạng #${{topRank}} Top 10 Z_sum`
                    : `Tổng 5 số = ${{sum}}`;
                return `
                <tr class="hover:bg-brand-border/40 transition" data-rank="${{topRank || ''}}">
                    <td class="p-2.5 md:p-3 font-semibold text-brand-secondary">#${{d.draw_code}}</td>
                    <td class="p-2.5 md:p-3 text-gray-400">${{d.date}}</td>
                    <td class="p-2.5 md:p-3 font-bold">${{String(d.num1).padStart(2,'0')}}</td>
                    <td class="p-2.5 md:p-3 font-bold">${{String(d.num2).padStart(2,'0')}}</td>
                    <td class="p-2.5 md:p-3 font-bold">${{String(d.num3).padStart(2,'0')}}</td>
                    <td class="p-2.5 md:p-3 font-bold">${{String(d.num4).padStart(2,'0')}}</td>
                    <td class="p-2.5 md:p-3 font-bold">${{String(d.num5).padStart(2,'0')}}</td>
                    <td class="p-2.5 md:p-3 font-bold text-brand-accent">${{String(d.special).padStart(2,'0')}}</td>
                    <td class="p-2.5 md:p-3 whitespace-nowrap" title="${{zTitle}}">
                        <span class="inline-block px-2 py-0.5 rounded-lg text-xs font-bold border ${{zClass}}">${{zText}}${{topSubHtml}}</span>
                    </td>
                </tr>
            `;
            }}).join('');
            filterHistory();
        }}

        function filterHistory() {{
            const q = document.getElementById('historySearch').value.trim().toLowerCase();
            const rows = document.getElementById('historyTableBody').getElementsByTagName('tr');
            for (let i = 0; i < rows.length; i++) {{
                const row = rows[i];
                const rank = row.dataset.rank;
                const match = q === 'top10' ? !!rank : q.startsWith('t') ? !!rank && q === 't' + rank
                    : !q || row.textContent.toLowerCase().includes(q);
                row.style.display = match ? '' : 'none';
            }}
        }}

        function renderCharts() {{
            const ballCounts = Array(35).fill(0);
            const specCounts = Array(12).fill(0);
            DRAWS_DATA.forEach(d => {{
                [d.num1, d.num2, d.num3, d.num4, d.num5].forEach(n => ballCounts[n-1]++);
                specCounts[d.special-1]++;
            }});

            if (window.myBallChart) window.myBallChart.destroy();
            window.myBallChart = new Chart(document.getElementById('chartBalls'), {{
                type: 'bar',
                data: {{
                    labels: Array.from({{length: 35}}, (_, i) => String(i+1).padStart(2,'0')),
                    datasets: [{{
                        label: 'Số lần xuất hiện',
                        data: ballCounts,
                        backgroundColor: '#3b82f6'
                    }}]
                }},
                options: {{
                    responsive: true,
                    plugins: {{ legend: {{ display: false }} }},
                    scales: {{
                        y: {{ beginAtZero: true, grid: {{ color: '#313244' }} }},
                        x: {{ grid: {{ display: false }} }}
                    }}
                }}
            }});

            if (window.mySpecChart) window.mySpecChart.destroy();
            window.mySpecChart = new Chart(document.getElementById('chartSpecial'), {{
                type: 'bar',
                data: {{
                    labels: Array.from({{length: 12}}, (_, i) => 'ĐB ' + String(i+1).padStart(2,'0')),
                    datasets: [{{
                        label: 'Số lần xuất hiện',
                        data: specCounts,
                        backgroundColor: '#ef4444'
                    }}]
                }},
                options: {{
                    responsive: true,
                    plugins: {{ legend: {{ display: false }} }},
                    scales: {{
                        y: {{ beginAtZero: true, grid: {{ color: '#313244' }} }},
                        x: {{ grid: {{ display: false }} }}
                    }}
                }}
            }});
        }}

        // Initialize App
        loadLocalStorageDraws();
        loadWheelList();
        updateAppViews();
        renderWheelList();
        // Tự động kiểm tra và tải kỳ mới nhất từ GitHub khi vừa mở web
        setTimeout(() => {{
            syncFromCloud(true);
        }}, 800);
    </script>
</body>
</html>
"""

html_content = html_content.replace("<!-- TOP10_DUEL -->", render_top10_duel(html_content), 1)

with open(os.path.join(BASE_DIR, "index.html"), "w", encoding="utf-8") as f:
    f.write(html_content)

os.makedirs(os.path.join(BASE_DIR, "docs"), exist_ok=True)
with open(os.path.join(BASE_DIR, "docs/index.html"), "w", encoding="utf-8") as f:
    f.write(html_content)

print("[✓] Đã tạo index.html và docs/index.html với điểm cấu trúc SQS và 2 vé chính rời nhau.")
