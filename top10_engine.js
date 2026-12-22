'use strict';
// Node-only replay of the generated page. The browser always uses its own crypto.
const html = require('fs').readFileSync(`${__dirname}/index.html`, 'utf8');
const script = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('// Initialize App'));
const engineHash = require('crypto').createHash('sha256')
    .update(script.replace(/^ +const BASE_DRAWS = .*;$/m, '')).digest('hex');

module.exports = function createEngine(seed) {
    const crypto = {getRandomValues(buf) {
        seed ^= seed << 13;
        seed ^= seed >>> 17;
        seed ^= seed << 5;
        buf[0] = seed;
        return buf;
    }};
    return new Function('globalThis', 'engineHash', `${script}
        const draws = getAllDraws();
        return {draws, engineHash, CALIBRATION_LAST_DRAW,
            before(id) {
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
