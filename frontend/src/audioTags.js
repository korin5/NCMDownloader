// 在内存中为音频 Blob 写入元数据标签（MP3: ID3v2.3，FLAC: Vorbis Comment + PICTURE）。
// 只做 Blob 切片拼接，不复制整段音频，避免大文件占用额外内存。
// MP3 使用 ID3v2.3 + UTF-16：Windows 资源管理器的属性/缩略图只可靠支持 v2.3。

import { toSecureUrl } from './url';

const encoder = new TextEncoder();

function bytes(...values) {
    return Uint8Array.from(values);
}

function concat(chunks) {
    const total = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
    const out = new Uint8Array(total);
    let offset = 0;
    for (const chunk of chunks) {
        out.set(chunk, offset);
        offset += chunk.length;
    }
    return out;
}

function uint32be(value) {
    return bytes((value >>> 24) & 0xff, (value >>> 16) & 0xff, (value >>> 8) & 0xff, value & 0xff);
}

function uint24be(value) {
    return bytes((value >>> 16) & 0xff, (value >>> 8) & 0xff, value & 0xff);
}

function uint32le(value) {
    return bytes(value & 0xff, (value >>> 8) & 0xff, (value >>> 16) & 0xff, (value >>> 24) & 0xff);
}

// 标签头大小使用同步安全整数（v2.3/v2.4 均为每字节最高位为 0）
function synchsafe(value) {
    return bytes((value >>> 21) & 0x7f, (value >>> 14) & 0x7f, (value >>> 7) & 0x7f, value & 0x7f);
}

// ID3v2.3 文本编码 0x01：带 BOM 的 UTF-16LE
function utf16leWithBom(text) {
    const out = new Uint8Array(2 + text.length * 2);
    out[0] = 0xff;
    out[1] = 0xfe;
    for (let i = 0; i < text.length; i += 1) {
        const code = text.charCodeAt(i);
        out[2 + i * 2] = code & 0xff;
        out[3 + i * 2] = (code >> 8) & 0xff;
    }
    return out;
}

// 规范化封面 MIME，CDN 常返回非标准的 image/jpg
function normalizeImageMime(mime) {
    const value = String(mime || '').toLowerCase();
    if (value.includes('png')) return 'image/png';
    if (value.includes('webp')) return 'image/webp';
    if (value.includes('gif')) return 'image/gif';
    return 'image/jpeg';
}

/* ---------------- ID3v2（MP3） ---------------- */

function id3TextFrame(id, text) {
    const body = concat([bytes(0x01), utf16leWithBom(text)]);
    return concat([encoder.encode(id), uint32be(body.length), bytes(0, 0), body]);
}

function id3ApicFrame(image, mime) {
    const body = concat([
        bytes(0x00), // 描述与 MIME 使用 ISO-8859-1
        encoder.encode(normalizeImageMime(mime)),
        bytes(0),
        bytes(0x03), // 图片类型：封面（front cover）
        bytes(0), // 空描述
        image
    ]);
    return concat([encoder.encode('APIC'), uint32be(body.length), bytes(0, 0), body]);
}

function buildId3v2(meta) {
    const frames = [];
    if (meta.title) frames.push(id3TextFrame('TIT2', meta.title));
    if (meta.artist) frames.push(id3TextFrame('TPE1', meta.artist));
    if (meta.album) frames.push(id3TextFrame('TALB', meta.album));
    if (meta.coverBytes && meta.coverBytes.length) {
        frames.push(id3ApicFrame(meta.coverBytes, meta.coverMime));
    }

    const frameData = concat(frames);
    return concat([encoder.encode('ID3'), bytes(3, 0, 0), synchsafe(frameData.length), frameData]);
}

async function addMp3Tags(blob, meta) {
    const header = new Uint8Array(await blob.slice(0, 10).arrayBuffer());
    let offset = 0;

    if (header.length === 10 && header[0] === 0x49 && header[1] === 0x44 && header[2] === 0x33) {
        const version = header[3];
        const flags = header[5];
        const size = version === 4
            ? ((header[6] & 0x7f) << 21) | ((header[7] & 0x7f) << 14) | ((header[8] & 0x7f) << 7) | (header[9] & 0x7f)
            : (header[6] << 24) | (header[7] << 16) | (header[8] << 8) | header[9];
        offset = 10 + size + ((flags & 0x10) ? 10 : 0); // 0x10 = 带 footer
    }

    const tag = buildId3v2(meta);
    return new Blob([tag, blob.slice(offset)], { type: blob.type || 'audio/mpeg' });
}

/* ---------------- FLAC ---------------- */

function buildVorbisComment(meta) {
    const vendor = encoder.encode('Netease_url');
    const comments = [];
    if (meta.title) comments.push(`TITLE=${meta.title}`);
    if (meta.artist) comments.push(`ARTIST=${meta.artist}`);
    if (meta.album) comments.push(`ALBUM=${meta.album}`);

    const parts = [uint32le(vendor.length), vendor, uint32le(comments.length)];
    for (const comment of comments) {
        const encoded = encoder.encode(comment);
        parts.push(uint32le(encoded.length), encoded);
    }
    return concat(parts);
}

function buildFlacPicture(meta) {
    const mime = encoder.encode(normalizeImageMime(meta.coverMime));
    const description = encoder.encode('');
    const width = meta.coverWidth || 0;
    const height = meta.coverHeight || 0;
    const data = meta.coverBytes;

    return concat([
        uint32be(3), // 图片类型：封面
        uint32be(mime.length), mime,
        uint32be(description.length), description,
        uint32be(width), uint32be(height), uint32be(24), uint32be(0),
        uint32be(data.length), data
    ]);
}

async function addFlacTags(blob, meta) {
    const signature = new Uint8Array(await blob.slice(0, 4).arrayBuffer());
    if (signature.length < 4
        || signature[0] !== 0x66 || signature[1] !== 0x4c
        || signature[2] !== 0x61 || signature[3] !== 0x43) {
        return blob;
    }

    const blocks = [];
    let offset = 4;
    let isLast = false;

    while (!isLast) {
        const header = new Uint8Array(await blob.slice(offset, offset + 4).arrayBuffer());
        if (header.length < 4) return blob;

        isLast = (header[0] & 0x80) !== 0;
        const type = header[0] & 0x7f;
        const length = (header[1] << 16) | (header[2] << 8) | header[3];
        blocks.push({ type, data: blob.slice(offset + 4, offset + 4 + length) });
        offset += 4 + length;
    }

    if (!blocks.some((block) => block.type === 0)) return blob; // 缺少 STREAMINFO

    const comment = new Blob([buildVorbisComment(meta)]);
    const picture = meta.coverBytes && meta.coverBytes.length <= 0xffffff
        ? new Blob([buildFlacPicture(meta)])
        : null;

    const output = [];
    for (const block of blocks) {
        // 丢弃旧的 VORBIS_COMMENT(4) 与 PICTURE(6)，在 STREAMINFO 后插入新标签
        if (block.type === 4 || block.type === 6) continue;

        output.push({ type: block.type, data: block.data });

        if (block.type === 0) {
            output.push({ type: 4, data: comment });
            if (picture) output.push({ type: 6, data: picture });
        }
    }

    const parts = [bytes(0x66, 0x4c, 0x61, 0x43)]; // "fLaC"
    output.forEach((block, index) => {
        const last = index === output.length - 1;
        parts.push(bytes((last ? 0x80 : 0) | block.type), uint24be(block.data.size), block.data);
    });
    parts.push(blob.slice(offset)); // 音频帧原样保留

    return new Blob(parts, { type: blob.type || 'audio/flac' });
}

/* ---------------- 封面与辅助 ---------------- */

function imageSize(data) {
    if (!data || data.length < 24) return { width: 0, height: 0 };

    // PNG
    if (data[0] === 0x89 && data[1] === 0x50 && data[2] === 0x4e && data[3] === 0x47) {
        const width = ((data[16] << 24) | (data[17] << 16) | (data[18] << 8) | data[19]) >>> 0;
        const height = ((data[20] << 24) | (data[21] << 16) | (data[22] << 8) | data[23]) >>> 0;
        return { width, height };
    }

    // JPEG
    if (data[0] === 0xff && data[1] === 0xd8) {
        let index = 2;
        while (index + 9 < data.length) {
            if (data[index] !== 0xff) {
                index += 1;
                continue;
            }

            const marker = data[index + 1];
            if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) {
                index += 2;
                continue;
            }

            const length = (data[index + 2] << 8) | data[index + 3];
            const isFrameHeader = marker >= 0xc0 && marker <= 0xcf
                && marker !== 0xc4 && marker !== 0xc8 && marker !== 0xcc;
            if (isFrameHeader) {
                return {
                    height: (data[index + 5] << 8) | data[index + 6],
                    width: (data[index + 7] << 8) | data[index + 8]
                };
            }
            index += 2 + length;
        }
    }

    return { width: 0, height: 0 };
}

async function fetchCover(song) {
    const raw = song && song.picUrl;
    if (!raw) return null;

    let url = toSecureUrl(raw);
    try {
        const parsed = new URL(url);
        parsed.searchParams.delete('param'); // 尽量取原图
        url = parsed.toString();
    } catch (e) {
        // 保留原始 URL
    }

    try {
        const response = await fetch(url);
        if (!response.ok) return null;

        const coverBytes = new Uint8Array(await response.arrayBuffer());
        const coverMime = (response.headers.get('Content-Type') || 'image/jpeg').split(';')[0].trim();
        const { width, height } = imageSize(coverBytes);
        return { coverBytes, coverMime, coverWidth: width, coverHeight: height };
    } catch (e) {
        return null;
    }
}

/**
 * 给音频 Blob 写入曲名/歌手/专辑/封面标签。
 * 支持 mp3（ID3v2.4）与 flac（Vorbis Comment + PICTURE），其他格式原样返回。
 */
export async function writeAudioTags(blob, type, song) {
    const extension = String(type || '').toLowerCase();
    if (extension !== 'mp3' && extension !== 'flac') return blob;

    const cover = await fetchCover(song);
    const cleanText = (value) => String(value || '').replace(/\ufeff/g, '').trim();
    const meta = {
        title: cleanText(song && song.name),
        artist: cleanText(song && song.artists),
        album: cleanText(song && song.album),
        coverBytes: cover ? cover.coverBytes : null,
        coverMime: cover ? cover.coverMime : '',
        coverWidth: cover ? cover.coverWidth : 0,
        coverHeight: cover ? cover.coverHeight : 0
    };

    if (extension === 'flac') return addFlacTags(blob, meta);
    return addMp3Tags(blob, meta);
}
