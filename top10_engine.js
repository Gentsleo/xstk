'use strict';
// Node-only replay of the generated page. The browser always uses its own crypto.
const fromBuild = process.argv[2] === '--duel' && process.argv[3] === '--stdin';
const html = require('fs').readFileSync(fromBuild ? 0 : `${__dirname}/index.html`, 'utf8');
const start = html.lastIndexOf('<script>');
const end = html.lastIndexOf('// Initialize App');
const script = html.slice(start + 8, end);
const withoutData = script.replace(/^ +const BASE_DRAWS = .*;$/m, '');
if (start < 0 || end <= start || script === withoutData) throw new Error('Unrecognized generated web engine');
const engineHash = require('crypto').createHash('sha256').update(withoutData).digest('hex');

module.exports = function createEngine(seed) {
    const crypto = {
        reset(value) {
            if (!Number.isInteger(value) || !(value >>> 0)) throw new Error('Seed must be a nonzero integer');
            seed = value;
        },
        getRandomValues(buf) {
            seed ^= seed << 13;
            seed ^= seed >>> 17;
            seed ^= seed << 5;
            buf[0] = seed;
            return buf;
        }
    };
    crypto.reset(seed);
    return new Function('globalThis', 'engineHash', `${script}
        const draws = getAllDraws();
        // Browser merging sorts and deduplicates; reject a broken source first.
        if (draws.length !== BASE_DRAWS.length || BASE_DRAWS.some((d, i) => d.draw_id !== i + 1)) {
            throw new Error('Dữ liệu gốc thiếu kỳ, trùng hoặc sai thứ tự.');
        }
        return {draws, engineHash, CALIBRATION_LAST_DRAW,
            before(id, drawSeed) {
                if (drawSeed !== undefined) globalThis.crypto.reset(drawSeed);
                DRAWS_DATA = draws.filter(d => d.draw_id < id);
                learnedTop10 = blendedTop10 = null;
            },
            replayTop10, top10Component, top10HitUtility, top10Blend, top10SetsForSum,
            scoreTop10Candidate, betterTop10Candidate, adaptiveTop10Ticket, TOP10_EXPERT_NAMES,
            computeTop10ZStats, eligibleTop10Sums, computeElasticWindowModel,
            sampleElasticBipolarTop10ZPair, prioritizeTop10Pair, chooseDisjointSpecialPair,
            scoreMain, top10ShapeWeight, weightedSumSampler, top10SumWeight, fixedTop10Ticket,
            secureUniform01};
    `)({crypto}, engineHash);
};
