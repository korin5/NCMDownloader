export function getAliasText(song) {
    return String(song?.alias || song?.translated_name || '').trim();
}
