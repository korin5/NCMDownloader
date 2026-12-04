export function getBpmInfo(raw) {
    if (!Number.isFinite(raw) || raw <= 0) {
        return { raw, bpm: raw };
    }

    const original = Math.round(raw * 10) / 10;
    const fraction = Math.round((original - Math.floor(original)) * 10) / 10;
    let bpm = original;

    if (fraction === 0.4 || fraction === 0.5 || fraction === 0.6) {
        const halfStep = Math.floor(original) + 0.5;
        bpm = Math.round(halfStep * 2);
    } else if (fraction === 0.9 || fraction === 0.1) {
        bpm = Math.round(original);
    }

    return {
        raw: original,
        bpm
    };
}
