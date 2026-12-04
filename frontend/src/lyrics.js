const TIMESTAMP_RE = /\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]/g;

export function parseLyric(text) {
    return String(text || '')
        .split(/\r?\n/)
        .map((line) => line.replace(TIMESTAMP_RE, '').trim())
        .filter((line) => line && !/^\[[^\]]+\]$/.test(line));
}
