// Embedded by generate_web_app.py. Only real main-ball results update this model.
const TOP10_TOTAL = 324632;
const TOP10_FAIR_THREE = 4501 / TOP10_TOTAL;
const TOP10_EXPERT_NAMES = ['Đều', 'Nóng 10', 'Lạnh 10', 'Nóng 20', 'Lạnh 20', 'Tăng tốc', 'Đảo chiều'];

// Recurrence for the elementary symmetric polynomials e_0 ... e_5.
// A component gives any five-set S probability product(w[b], b in S) / e_5.
function top10Component(weights, share) {
    const e = [1, 0, 0, 0, 0, 0];
    for (let b = 1; b <= 35; b++) {
        for (let k = 5; k > 0; k--) e[k] += weights[b] * e[k - 1];
    }
    return {weights, share, e};
}

function top10Experts(short, long, shares) {
    const weights = shares.map(() => new Float64Array(36));
    const tilt = z => Math.exp(0.18 * Math.max(-2.5, Math.min(2.5, z)));
    for (let b = 1; b <= 35; b++) {
        weights[0][b] = 1;
        weights[1][b] = tilt((7 * short[b] - 10) / Math.sqrt(60));
        weights[2][b] = 1 / weights[1][b];
        weights[3][b] = tilt((7 * long[b] - 20) / Math.sqrt(120));
        weights[4][b] = 1 / weights[3][b];
        // Contrast the latest 10 with the preceding, non-overlapping 10.
        weights[5][b] = tilt(7 * (2 * short[b] - long[b]) / Math.sqrt(120));
        weights[6][b] = 1 / weights[5][b];
    }
    return weights.map((w, i) => top10Component(w, shares[i]));
}

// Newest first, as in getAllDraws(). Score with yesterday's distribution before
// applying Bayes' rule and redistributing 2% to the prior (fixed share).
function replayTop10(draws, onScore) {
    if (draws.length < 20) throw new Error('Cần đủ 20 kỳ để học W10/W20.');
    const prior = TOP10_EXPERT_NAMES.map((_, i) => i ? 0.5 / (TOP10_EXPERT_NAMES.length - 1) : 0.5);
    const short = new Uint8Array(36), long = new Uint8Array(36);
    const recent = new Float64Array(100);
    let shares = prior, experts, scored = 0, logGain = 0;
    const balls = d => [d.num1, d.num2, d.num3, d.num4, d.num5].map(Number);
    for (let i = draws.length - 1; i >= 0; i--) {
        const nums = balls(draws[i]);
        const seen = draws.length - 1 - i;
        if (seen && Number(draws[i].draw_id) !== Number(draws[i + 1].draw_id) + 1) {
            throw new Error('Lịch sử thiếu kỳ hoặc sai thứ tự. Hãy đồng bộ trước khi tự học.');
        }
        if (new Set(nums).size !== 5 || nums.some(b => !Number.isInteger(b) || b < 1 || b > 35)) {
            throw new Error(`Bộ số kỳ #${draws[i].draw_id} không hợp lệ.`);
        }
        if (seen >= 20) {
            const masses = experts.map(({weights, share, e}) => {
                let p = share / e[5];
                for (const b of nums) p *= weights[b];
                return p;
            });
            const probability = masses.reduce((s, p) => s + p, 0);
            const gain = Math.log(probability * TOP10_TOTAL);
            if (onScore) onScore(draws[i], experts, gain);
            logGain += gain - recent[scored % recent.length];
            recent[scored % recent.length] = gain;
            scored++;
            shares = masses.map((p, j) => 0.98 * p / probability + 0.02 * prior[j]);
        }
        if (seen >= 10) for (const b of balls(draws[i + 10])) short[b]--;
        if (seen >= 20) for (const b of balls(draws[i + 20])) long[b]--;
        for (const b of nums) { short[b]++; long[b]++; }
        if (seen >= 19) experts = top10Experts(short, long, shares);
    }
    return {experts, scored, recentCount: Math.min(scored, recent.length), logGain};
}

// The complement includes the fixed second ticket: it is excluded from our
// choice, NOT from the actual draw. Bounded tilts keep subtraction well scaled.
function top10HitUtility(nums, experts) {
    let utility = 0;
    for (const {weights, share, e} of experts) {
        let a = 0, b = 0, c = 0, d = 0, f = 0;
        for (const n of nums) {
            const w = weights[n];
            f += w * d;
            d += w * c;
            c += w * b;
            b += w * a;
            a += w;
        }
        const other1 = e[1] - a;
        const other2 = e[2] - b - a * other1;
        utility += share * (c * other2 + d * other1 + f) / e[5];
    }
    return utility;
}

function top10Blend(short, long) {
    return short.logProbs.map((x, b) => (x + long.logProbs[b]) / 2);
}

function top10SetsForSum(sum) {
    const sets = [];
    for (let a = 1; a <= 31; a++)
    for (let b = a + 1; b <= 32; b++)
    for (let c = b + 1; c <= 33; c++) {
        const rest = sum - a - b - c;
        for (let d = Math.max(c + 1, rest - 35); 2 * d < rest; d++) {
            const nums = [a, b, c, d, rest - d];
            const score = scoreMain(nums);
            if (score.modelAccepted) sets.push({nums, score});
        }
    }
    return sets;
}

function scoreTop10Candidate(t, stats, experts) {
    t.base = top10ShapeWeight(t.score, stats);
    t.utility = top10HitUtility(t.nums, experts);
    t.soft = t.base * (t.utility / TOP10_FAIR_THREE) ** 4;
}

function betterTop10Candidate(t, best) {
    return !best || t.utility > best.utility || (t.utility === best.utility && t.base > best.base);
}

function adaptiveTop10Ticket(stats, fixed, experts, hard) {
    const sets = top10SetsForSum(stats.sum);
    let total = 0, count = 0, best = null;
    for (const t of sets) {
        if (t.nums.some(b => fixed.includes(b))) continue;
        scoreTop10Candidate(t, stats, experts);
        count++;
        total += t.soft;
        if (betterTop10Candidate(t, best)) best = t;
    }
    if (!best) throw new Error(`Không có vé hợp lệ rời vé gốc với tổng ${stats.sum}.`);
    if (hard) return {nums: best.nums, count};
    let r = secureUniform01() * total;
    const chosen = sets.find(t => t.soft && (r -= t.soft) < 0);
    return {nums: chosen.nums, count};
}
