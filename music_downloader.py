"""网易云音乐下载器：同步落盘，并用 mutagen 写入元数据与封面。"""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

import requests
from mutagen import File as MutagenFile
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, COMM, ID3, PictureType, TALB, TIT2, TPE1, TPE2, TRCK
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

from music_api import APIException, NeteaseAPI


@dataclass
class MusicInfo:
    id: int
    name: str
    artists: str
    album: str
    pic_url: str
    duration: int
    track_number: int
    download_url: str
    file_type: str
    file_size: int
    quality: str
    lyric: str = ""
    tlyric: str = ""


@dataclass
class DownloadResult:
    success: bool
    file_path: Optional[str] = None
    file_size: int = 0
    error_message: str = ""
    music_info: Optional[MusicInfo] = None


class DownloadException(Exception):
    pass


# API 返回的 type -> 文件扩展名
API_TYPE_TO_EXT = {
    "mp3": ".mp3",
    "flac": ".flac",
    "m4a": ".m4a",
    "mp4": ".mp4",
    "ogg": ".ogg",
    "opus": ".opus",
}


class MusicDownloader:
    """网易云音乐下载器。"""

    def __init__(self, download_dir: str = "downloads"):
        self.download_dir = Path(download_dir)
        self.download_dir.mkdir(exist_ok=True)
        self.api = NeteaseAPI()

    def _sanitize_filename(self, filename: str) -> str:
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        filename = filename.strip(' .')
        if len(filename) > 200:
            filename = filename[:200]
        return filename or "unknown"

    def _determine_file_extension(
        self,
        url: str,
        content_type: str = "",
        api_type: str = "",
    ) -> str:
        """优先级：API type > URL 后缀 > Content-Type > mp3。"""
        api_type = (api_type or "").lower()
        if api_type in API_TYPE_TO_EXT:
            return API_TYPE_TO_EXT[api_type]

        url_lower = url.lower()
        if ".flac" in url_lower:
            return ".flac"
        if ".mp3" in url_lower:
            return ".mp3"
        if ".m4a" in url_lower or ".mp4" in url_lower:
            return ".m4a"

        content_type = (content_type or "").lower()
        if "flac" in content_type:
            return ".flac"
        if "mpeg" in content_type or "mp3" in content_type:
            return ".mp3"
        if "mp4" in content_type or "m4a" in content_type:
            return ".m4a"

        return ".mp3"

    def get_music_info(
        self,
        music_id: int,
        quality: str = "standard",
        cookies: Optional[Dict[str, str]] = None,
    ) -> MusicInfo:
        """获取歌曲信息与下载地址；cookies 为空时以未登录状态请求。"""
        try:
            request_cookies = cookies or {}

            url_result = self.api.get_song_url(music_id, quality, request_cookies)
            if not url_result.get("data") or not url_result["data"]:
                raise DownloadException(f"无法获取音乐ID {music_id} 的播放链接")

            song_data = url_result["data"][0]
            download_url = song_data.get("url", "")
            if not download_url:
                raise DownloadException(f"音乐ID {music_id} 无可用的下载链接")

            detail_result = self.api.get_song_detail(music_id)
            if not detail_result.get("songs") or not detail_result["songs"]:
                raise DownloadException(f"无法获取音乐ID {music_id} 的详细信息")

            song_detail = detail_result["songs"][0]

            lyric_result = self.api.get_lyric(music_id, request_cookies)
            lyric = lyric_result.get("lrc", {}).get("lyric", "") if lyric_result else ""
            tlyric = lyric_result.get("tlyric", {}).get("lyric", "") if lyric_result else ""

            artists = "/".join(a["name"] for a in song_detail.get("ar", []))

            return MusicInfo(
                id=music_id,
                name=song_detail.get("name", "未知歌曲"),
                artists=artists or "未知艺术家",
                album=song_detail.get("al", {}).get("name", "未知专辑"),
                pic_url=song_detail.get("al", {}).get("picUrl", ""),
                duration=song_detail.get("dt", 0) // 1000,
                track_number=song_detail.get("no", 0),
                download_url=download_url,
                file_type=song_data.get("type", "mp3").lower(),
                file_size=song_data.get("size", 0),
                quality=quality,
                lyric=lyric,
                tlyric=tlyric,
            )

        except APIException as e:
            raise DownloadException(f"API调用失败: {e}")
        except Exception as e:
            raise DownloadException(f"获取音乐信息时发生错误: {e}")

    def _build_file_path(self, music_info: MusicInfo) -> Path:
        filename = f"{music_info.artists} - {music_info.name}"
        safe = self._sanitize_filename(filename)
        ext = self._determine_file_extension(
            music_info.download_url,
            api_type=music_info.file_type,
        )
        return self.download_dir / f"{safe}{ext}"

    def download_music_file(
        self,
        music_id: int,
        quality: str = "standard",
        cookies: Optional[Dict[str, str]] = None,
    ) -> DownloadResult:
        """下载音乐到本地；cookies 为空时以未登录状态请求。"""
        try:
            music_info = self.get_music_info(music_id, quality, cookies)
            file_path = self._build_file_path(music_info)

            if file_path.exists():
                return DownloadResult(
                    success=True,
                    file_path=str(file_path),
                    file_size=file_path.stat().st_size,
                    music_info=music_info,
                )

            response = requests.get(music_info.download_url, stream=True, timeout=30)
            response.raise_for_status()
            with open(file_path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

            self._write_metadata(file_path, music_info)

            return DownloadResult(
                success=True,
                file_path=str(file_path),
                file_size=file_path.stat().st_size,
                music_info=music_info,
            )

        except DownloadException:
            raise
        except requests.RequestException as e:
            return DownloadResult(success=False, error_message=f"下载请求失败: {e}")
        except Exception as e:
            return DownloadResult(success=False, error_message=f"下载过程中发生错误: {e}")

    def _write_metadata(self, file_path: Path, music_info: MusicInfo) -> bool:
        """写入标题、艺术家、专辑、音轨与封面；失败不影响主流程。"""
        if not file_path.exists():
            print(f"跳过元数据写入: 文件不存在 {file_path}")
            return False

        try:
            audio = MutagenFile(str(file_path))
            if audio is None:
                print(f"跳过元数据写入: 不支持的格式 {file_path.suffix}")
                return False

            cover_data, cover_mime = self._download_cover(music_info.pic_url)

            if isinstance(audio, MP3):
                self._write_id3(audio, music_info, cover_data, cover_mime)
            elif isinstance(audio, FLAC):
                self._write_flac(audio, music_info, cover_data, cover_mime)
            elif isinstance(audio, MP4):
                self._write_mp4(audio, music_info, cover_data, cover_mime)
            elif isinstance(audio, (OggVorbis, OggOpus)):
                self._write_vorbis(audio, music_info, cover_data, cover_mime)
            else:
                print(f"跳过元数据写入: 不支持的格式 {file_path.suffix}")
                return False

            audio.save()
            return True
        except Exception as e:
            print(f"写入元数据失败: {e}")
            return False

    @staticmethod
    def _download_cover(pic_url: str) -> tuple[Optional[bytes], str]:
        if not pic_url:
            return None, ""
        try:
            response = requests.get(pic_url, timeout=10)
            response.raise_for_status()
            data = response.content
        except Exception as e:
            print(f"封面下载失败，跳过封面写入: {e}")
            return None, ""

        mime = "image/png" if data.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
        return data, mime

    @staticmethod
    def _write_id3(audio: MP3, info: MusicInfo, cover: Optional[bytes], cover_mime: str) -> None:
        if audio.tags is None:
            audio.tags = ID3()
        tags = audio.tags
        tags.setall("TIT2", [TIT2(encoding=3, text=[info.name])])
        tags.setall("TPE1", [TPE1(encoding=3, text=[info.artists])])
        tags.setall("TALB", [TALB(encoding=3, text=[info.album])])
        tags.setall("TPE2", [TPE2(encoding=3, text=[info.artists])])
        tags.setall("COMM", [COMM(encoding=3, lang="eng", desc="", text=["Downloaded from Netease Cloud Music"])])
        if info.track_number > 0:
            tags.setall("TRCK", [TRCK(encoding=3, text=[str(info.track_number)])])
        if cover:
            tags.setall("APIC", [APIC(encoding=3, mime=cover_mime, type=3, desc="Cover", data=cover)])

    @staticmethod
    def _write_flac(audio: FLAC, info: MusicInfo, cover: Optional[bytes], cover_mime: str) -> None:
        audio["title"] = info.name
        audio["artist"] = info.artists
        audio["album"] = info.album
        audio["albumartist"] = info.artists
        audio["comment"] = "Downloaded from Netease Cloud Music"
        if info.track_number > 0:
            audio["tracknumber"] = str(info.track_number)
        if cover:
            picture = Picture()
            picture.type = PictureType.COVER_FRONT
            picture.mime = cover_mime
            picture.desc = "Cover"
            picture.data = cover
            audio.clear_pictures()
            audio.add_picture(picture)

    @staticmethod
    def _write_mp4(audio: MP4, info: MusicInfo, cover: Optional[bytes], cover_mime: str) -> None:
        if audio.tags is None:
            audio.add_tags()
        tags = audio.tags
        tags["\xa9nam"] = [info.name]
        tags["\xa9ART"] = [info.artists]
        tags["\xa9alb"] = [info.album]
        tags["aART"] = [info.artists]
        tags["\xa9cmt"] = ["Downloaded from Netease Cloud Music"]
        if info.track_number > 0:
            tags["trkn"] = [(info.track_number, 0)]
        if cover:
            image_format = MP4Cover.FORMAT_PNG if cover_mime == "image/png" else MP4Cover.FORMAT_JPEG
            tags["covr"] = [MP4Cover(cover, imageformat=image_format)]

    @staticmethod
    def _write_vorbis(audio, info: MusicInfo, cover: Optional[bytes], cover_mime: str) -> None:
        if audio.tags is None:
            raise ValueError("文件缺少 Vorbis 注释块")
        audio["title"] = info.name
        audio["artist"] = info.artists
        audio["album"] = info.album
        audio["albumartist"] = info.artists
        audio["comment"] = "Downloaded from Netease Cloud Music"
        if info.track_number > 0:
            audio["tracknumber"] = str(info.track_number)
        if cover:
            picture = Picture()
            picture.type = PictureType.COVER_FRONT
            picture.mime = cover_mime
            picture.desc = "Cover"
            picture.data = cover
            audio["metadata_block_picture"] = base64.b64encode(picture.write()).decode("ascii")
