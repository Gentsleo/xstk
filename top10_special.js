'use strict';

// Newest first. Only the special column contributes, never the five main balls.
function specialModel(draws) {
    const counts = new Uint8Array(12);
    const recent = Math.min(20, draws.length);
    const window = Math.min(45, draws.length);
    let low = 0;
    for (let i = 0; i < window; i++) {
        const n = Number(draws[i].special);
        if (!Number.isInteger(n) || n < 1 || n > 12) {
            throw new Error('Số đặc biệt trong lịch sử phải từ 01 đến 12.');
        }
        counts[n - 1]++;
        if (i < recent && n <= 6) low++;
    }
    const high = recent - low;
    const lowShare = 0.5 + 0.02 * Math.sign(low - high);
    const weights = Float64Array.from(counts, count => (1 + count) ** -0.25);
    for (const start of [0, 6]) {
        let sum = 0;
        for (let i = start; i < start + 6; i++) sum += weights[i];
        const scale = (start === 0 ? lowShare : 1 - lowShare) / sum;
        for (let i = start; i < start + 6; i++) weights[i] *= scale;
    }
    // Condition on distinct specials, preserving symmetry between tickets.
    const mass = weights.reduce((total, w) => total + w * (1 - w), 0);
    return {weights, mass, low, high, window};
}

// u is a fresh secureUniform01() variate. Each ordered pair has mass wi*wj.
function sampleSpecialPair({weights, mass}, u) {
    let r = u * mass;
    for (let i = 0; i < weights.length; i++) {
        for (let j = 0; j < weights.length; j++) {
            if (i === j) continue;
            r -= weights[i] * weights[j];
            if (r < 0) return [i + 1, j + 1];
        }
    }
    throw new RangeError('Không thể rút cặp số đặc biệt.');
}

function bindTop10Special() {
    const mode = document.getElementById('top10SpecialMode');
    const summary = document.getElementById('top10SpecialSummary');
    const odds = document.getElementById('top10SpecialOdds');
    const fmt = n => String(n).padStart(2, '0');
    let history, model, displayedMode;

    function refresh(newMainPair) {
        const tickets = CURRENT_TOP10Z_TICKETS;
        if (!tickets.length) return;
        const weighted = mode.value === 'weighted';
        const changed = displayedMode !== mode.value || history !== DRAWS_DATA;
        let pair;
        try {
            if (weighted) {
                if (changed) model = specialModel(DRAWS_DATA);
                pair = sampleSpecialPair(model, secureUniform01());
            } else if (!newMainPair) {
                pair = chooseDisjointSpecialPair();
            }
        } catch (error) {
            summary.textContent = `${error.message} Chưa đổi số đặc biệt trên vé.`;
            odds.replaceChildren();
            displayedMode = null;
            return;
        }
        if (pair) {
            tickets.forEach((ticket, i) => {
                ticket.special = pair[i];
                document.querySelector(`#z${i + 1}Balls .ball-special`).textContent = fmt(pair[i]);
            });
            updateAddWheelButtonState();
        }
        if (!newMainPair) showToast('Đã rút lại hai số đặc biệt, giữ nguyên 10 số chính.');
        if (!changed) return;
        displayedMode = mode.value;
        history = DRAWS_DATA;
        summary.textContent = weighted
            ? `W${model.low + model.high}: 01–06 có ${model.low} lượt, 07–12 có ${model.high} lượt. Trong mỗi nhóm, ưu tiên nhẹ số ít xuất hiện ở W${model.window}.`
            : 'Rút đều từ 01 đến 12, không dùng lịch sử.';
        odds.replaceChildren();
        for (let i = 0; i < 12; i++) {
            const w = weighted ? model.weights[i] : 0;
            const p = weighted ? w * (1 - w) / model.mass : 1 / 12;
            const cell = document.createElement('span');
            cell.className = 'rounded-lg bg-brand-dark px-2 py-1.5 text-center tabular-nums';
            cell.textContent = `${fmt(i + 1)} · ${(100 * p).toFixed(2).replace('.', ',')}%`;
            odds.appendChild(cell);
        }
    }

    // The registered main engine has no render callback. A new pool is published
    // once per pair, including after a history sync. Updating specials never changes it.
    new MutationObserver(() => refresh(true)).observe(document.getElementById('top10zPoolBalls'), {childList: true});
    mode.addEventListener('change', () => refresh(false));
    document.getElementById('top10SpecialRedraw').addEventListener('click', () => refresh(false));
}

if (typeof module !== 'undefined') module.exports = {specialModel, sampleSpecialPair};
