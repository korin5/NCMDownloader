"""网易云音乐 Flask 服务入口：搜索、歌曲信息、歌词、下载与扫码登录。"""

import argparse
import base64
import io
import logging
import os
import secrets
import socket
import sys
import threading
import time
import traceback
import webbrowser
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from urllib.parse import quote

import qrcode
import qrcode.image.svg
from flask import Flask, request, send_file, render_template, Response, session

try:
    from music_api import (
        NeteaseAPI, APIException, QRLoginManager,
        url_v1, name_v1, lyric_v1, search_music,
        playlist_detail, album_detail, get_account_profile,
    )
    from music_downloader import MusicDownloader, DownloadException
except ImportError as e:
    print(f"导入模块失败: {e}")
    print("请先安装依赖: pip install -r requirements.txt")
    sys.exit(1)


@dataclass
class APIConfig:
    """运行配置"""
    host: str = '0.0.0.0'
    port: int = 5000
    debug: bool = False
    downloads_dir: str = 'downloads'
    max_file_size: int = 500 * 1024 * 1024  # 500MB
    request_timeout: int = 30
    log_level: str = 'INFO'
    cors_origins: str = '*'


class APIResponse:
    """统一响应格式"""

    @staticmethod
    def success(data: Any = None, message: str = 'success', status_code: int = 200) -> Tuple[Dict[str, Any], int]:
        response = {
            'status': status_code,
            'success': True,
            'message': message
        }
        if data is not None:
            response['data'] = data
        return response, status_code
    
    @staticmethod
    def error(message: str, status_code: int = 400, error_code: Optional[str] = None) -> Tuple[Dict[str, Any], int]:
        response = {
            'status': status_code,
            'success': False,
            'message': message
        }
        if error_code:
            response['error_code'] = error_code
        return response, status_code


class MusicAPIService:
    LINEAR_QUALITY_ORDER = ['standard', 'exhigh', 'lossless']
    LEVEL_RANK = {'standard': 0, 'exhigh': 1, 'lossless': 2}
    
    def __init__(self, config: APIConfig):
        self.config = config
        self.logger = self._setup_logger()
        self.netease_api = NeteaseAPI()
        self.downloader = MusicDownloader()

        self.downloads_path = Path(config.downloads_dir)
        self.downloads_path.mkdir(exist_ok=True)

        self.logger.info(f"音乐API服务初始化完成，下载目录: {self.downloads_path.absolute()}")
    
    def _setup_logger(self) -> logging.Logger:
        logger = logging.getLogger('music_api')
        logger.setLevel(getattr(logging, self.config.log_level.upper()))

        if not logger.handlers:
            console_handler = logging.StreamHandler()
            console_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            console_handler.setFormatter(console_formatter)
            logger.addHandler(console_handler)

            try:
                file_handler = logging.FileHandler('music_api.log', encoding='utf-8')
                file_formatter = logging.Formatter(
                    '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s'
                )
                file_handler.setFormatter(file_formatter)
                logger.addHandler(file_handler)
            except Exception as e:
                logger.warning(f"无法创建日志文件: {e}")
        
        return logger
    
    def _get_cookies(self) -> Dict[str, str]:
        """读取当前会话中的登录 Cookie"""
        auth = session.get('netease_auth') or {}
        cookies = auth.get('cookies') or {}
        return dict(cookies) if cookies.get('MUSIC_U') else {}
    
    def _extract_music_id(self, id_or_url: str) -> str:
        """提取音乐ID"""
        try:
            # 处理短链接
            if '163cn.tv' in id_or_url:
                import requests
                response = requests.get(id_or_url, allow_redirects=False, timeout=10)
                id_or_url = response.headers.get('Location', id_or_url)
            
            # 处理网易云链接
            if 'music.163.com' in id_or_url:
                index = id_or_url.find('id=') + 3
                if index > 2:
                    return id_or_url[index:].split('&')[0]
            
            # 直接返回ID
            return str(id_or_url).strip()
            
        except Exception as e:
            self.logger.error(f"提取音乐ID失败: {e}")
            return str(id_or_url).strip()
    
    def _format_file_size(self, size_bytes: int) -> str:
        """格式化文件大小"""
        if size_bytes == 0:
            return "0B"
        
        units = ["B", "KB", "MB", "GB", "TB"]
        size = float(size_bytes)
        unit_index = 0
        
        while size >= 1024.0 and unit_index < len(units) - 1:
            size /= 1024.0
            unit_index += 1
        
        return f"{size:.2f}{units[unit_index]}"
    
    def _get_quality_display_name(self, quality: str) -> str:
        """获取音质显示名称"""
        quality_names = {
            'standard': "标准音质",
            'exhigh': "极高音质",
            'lossless': "无损音质"
        }
        return quality_names.get(quality, f"未知音质({quality})")
    
    def _probe_play_qualities(self, song_ids: List[int], cookies: Dict[str, str]) -> Dict[str, Dict[int, Dict[str, Any]]]:
        """探测歌曲当前账号实际可播放的最高音质"""
        try:
            return {
                'lossless': self.netease_api.get_song_url_levels(song_ids, 'lossless', cookies)
            }
        except Exception as e:
            self.logger.warning(f"探测音质失败: {e}")
            return {'lossless': {}}
    
    def _build_play_qualities(self, song_id: int, probes: Dict[str, Dict[int, Dict[str, Any]]]) -> Tuple[str, List[str]]:
        """生成当前账号可下载的音质列表。"""
        cap = probes.get('lossless', {}).get(int(song_id)) or {}
        max_level = (cap.get('level') or '') if cap.get('playable') else ''

        # 兼容旧接口可能返回的 higher，但不会对外暴露第四档
        if max_level == 'higher':
            max_level = 'exhigh'
        elif max_level and max_level not in self.LEVEL_RANK:
            max_level = 'lossless'
        
        qualities: List[str] = []
        if max_level in self.LEVEL_RANK:
            cap_rank = self.LEVEL_RANK[max_level]
            qualities = [
                level for level in self.LINEAR_QUALITY_ORDER
                if self.LEVEL_RANK[level] <= cap_rank
            ]
        
        return max_level, qualities
    
    def _validate_request_params(self, required_params: Dict[str, Any]) -> Optional[Tuple[Dict[str, Any], int]]:
        for param_name, param_value in required_params.items():
            if not param_value:
                return APIResponse.error(f"参数 '{param_name}' 不能为空", 400)
        return None
    
    def _safe_get_request_data(self) -> Dict[str, Any]:
        try:
            if request.method == 'GET':
                return dict(request.args)
            json_data = request.get_json(silent=True) or {}
            return {**dict(request.form), **json_data}
        except Exception as e:
            self.logger.error(f"获取请求数据失败: {e}")
            return {}


config = APIConfig()
app = Flask(__name__)


def _load_session_secret() -> str:
    """读取稳定的 Flask 会话密钥，避免重启后登录状态丢失"""
    env_secret = os.environ.get('FLASK_SECRET_KEY')
    if env_secret:
        return env_secret

    secret_path = Path(app.instance_path) / 'flask-secret'
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    if secret_path.exists():
        saved = secret_path.read_text(encoding='utf-8').strip()
        if saved:
            return saved

    generated = secrets.token_hex(32)
    secret_path.write_text(generated, encoding='utf-8')
    return generated


app.secret_key = _load_session_secret()
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)
api_service = MusicAPIService(config)


@app.before_request
def before_request():
    api_service.logger.info(
        f"{request.method} {request.path} - IP: {request.remote_addr} - "
        f"User-Agent: {request.headers.get('User-Agent', 'Unknown')}"
    )


@app.after_request
def after_request(response: Response) -> Response:
    response.headers.add('Access-Control-Allow-Origin', config.cors_origins)
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
    response.headers.add('Access-Control-Max-Age', '3600')
    api_service.logger.info(f"响应状态: {response.status_code}")
    return response


@app.errorhandler(400)
def handle_bad_request(e):
    return APIResponse.error("请求参数错误", 400)


@app.errorhandler(404)
def handle_not_found(e):
    return APIResponse.error("请求的资源不存在", 404)


@app.errorhandler(500)
def handle_internal_error(e):
    api_service.logger.error(f"服务器内部错误: {e}")
    return APIResponse.error("服务器内部错误", 500)


@app.route('/')
def index() -> str:
    asset_js = Path(app.static_folder) / 'dist' / 'assets' / 'app.js'
    try:
        asset_version = str(int(asset_js.stat().st_mtime))
    except OSError:
        asset_version = ''
    return render_template('search.html', asset_version=asset_version)


def _build_login_qr_data_url(unikey: str) -> str:
    qr = qrcode.QRCode(box_size=8, border=2)
    qr.add_data(f'https://music.163.com/login?codekey={unikey}')
    qr.make(fit=True)
    image = qr.make_image(image_factory=qrcode.image.svg.SvgPathImage)
    buffer = io.BytesIO()
    image.save(buffer)
    encoded = base64.b64encode(buffer.getvalue()).decode('ascii')
    return f'data:image/svg+xml;base64,{encoded}'


@app.route('/api/auth/status', methods=['GET'])
def auth_status():
    auth = session.get('netease_auth') or {}
    cookies = auth.get('cookies') or {}
    return APIResponse.success({
        'logged_in': bool(cookies.get('MUSIC_U')),
        'profile': auth.get('profile') or {}
    }, "获取登录状态成功")


@app.route('/api/login/qr', methods=['POST'])
def create_login_qr():
    try:
        manager = QRLoginManager()
        unikey = manager.generate_qr_key()
        if not unikey:
            return APIResponse.error("生成登录二维码失败", 502)

        session['login_qr_key'] = unikey
        session['login_qr_created_at'] = time.time()

        return APIResponse.success({
            'qr_image': _build_login_qr_data_url(unikey),
            'expires_in': 180
        }, "二维码已生成")
    except Exception as e:
        api_service.logger.error(f"生成登录二维码异常: {e}")
        return APIResponse.error(f"生成登录二维码失败: {str(e)}", 502)


@app.route('/api/login/qr/poll', methods=['GET'])
def poll_login_qr():
    unikey = session.get('login_qr_key')
    if not unikey:
        return APIResponse.error("二维码已失效，请刷新", 410)

    try:
        manager = QRLoginManager()
        code, cookies = manager.check_qr_login(unikey)

        if code == 803:
            if not cookies.get('MUSIC_U'):
                return APIResponse.error("登录成功但未获取到 Cookie", 502)

            profile = {}
            try:
                profile = get_account_profile(cookies)
            except Exception as e:
                api_service.logger.warning(f"获取账号信息失败: {e}")

            session['netease_auth'] = {
                'cookies': cookies,
                'profile': profile,
                'logged_in_at': int(time.time())
            }
            session.permanent = True
            session.pop('login_qr_key', None)
            session.pop('login_qr_created_at', None)

            return APIResponse.success({
                'status': 'success',
                'logged_in': True,
                'profile': profile
            }, "登录成功")

        if code == 802:
            return APIResponse.success({'status': 'scanned'}, "请在手机上确认登录")

        if code == 800:
            session.pop('login_qr_key', None)
            session.pop('login_qr_created_at', None)
            return APIResponse.success({'status': 'expired'}, "二维码已过期")

        if code == 801:
            return APIResponse.success({'status': 'waiting'}, "等待扫码")

        return APIResponse.error(f"登录失败，错误码：{code}", 502)
    except Exception as e:
        api_service.logger.error(f"轮询登录状态异常: {e}")
        return APIResponse.error(f"登录状态检查失败: {str(e)}", 502)


@app.route('/api/auth/logout', methods=['POST'])
def logout_account():
    session.pop('netease_auth', None)
    session.pop('login_qr_key', None)
    session.pop('login_qr_created_at', None)
    return APIResponse.success({'logged_in': False}, "已退出登录")


@app.route('/health', methods=['GET'])
def health_check():
    try:
        cookies = api_service._get_cookies()
        auth = session.get('netease_auth') or {}
        cookie_status = 'valid' if cookies else 'invalid'

        health_info = {
            'service': 'running',
            'timestamp': int(time.time()),
            'cookie_status': cookie_status,
            'cookie_count': len(cookies),
            'logged_in': bool(cookies),
            'profile': auth.get('profile') or None,
            'downloads_dir': str(api_service.downloads_path.absolute()),
            'version': '2.0.0'
        }

        return APIResponse.success(health_info, "API服务运行正常")
        
    except Exception as e:
        api_service.logger.error(f"健康检查失败: {e}")
        return APIResponse.error(f"健康检查失败: {str(e)}", 500)


@app.route('/song', methods=['GET', 'POST'])
@app.route('/Song_V1', methods=['GET', 'POST'])
def get_song_info():
    try:
        data = api_service._safe_get_request_data()
        song_ids = data.get('ids') or data.get('id')
        url = data.get('url')
        level = data.get('level', 'lossless')
        info_type = data.get('type', 'url')

        if not song_ids and not url:
            return APIResponse.error("必须提供 'ids'、'id' 或 'url' 参数")

        music_id = api_service._extract_music_id(song_ids or url)

        valid_levels = ['standard', 'exhigh', 'lossless']
        if level not in valid_levels:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(valid_levels)}")

        valid_types = ['url', 'name', 'lyric', 'json']
        if info_type not in valid_types:
            return APIResponse.error(f"无效的类型参数，支持: {', '.join(valid_types)}")

        cookies = api_service._get_cookies()

        if info_type == 'url':
            result = url_v1(music_id, level, cookies)
            if result and result.get('data') and len(result['data']) > 0:
                song_data = result['data'][0]
                response_data = {
                    'id': song_data.get('id'),
                    'url': song_data.get('url'),
                    'level': song_data.get('level'),
                    'quality_name': api_service._get_quality_display_name(song_data.get('level', level)),
                    'size': song_data.get('size'),
                    'size_formatted': api_service._format_file_size(song_data.get('size', 0)),
                    'type': song_data.get('type'),
                    'bitrate': song_data.get('br')
                }
                return APIResponse.success(response_data, "获取歌曲URL成功")
            else:
                return APIResponse.error("获取音乐URL失败，可能是版权限制或音质不支持", 404)
        
        elif info_type == 'name':
            result = name_v1(music_id)
            return APIResponse.success(result, "获取歌曲信息成功")
        
        elif info_type == 'lyric':
            result = lyric_v1(music_id, cookies)
            return APIResponse.success(result, "获取歌词成功")
        
        elif info_type == 'json':
            song_info = name_v1(music_id)
            url_info = url_v1(music_id, level, cookies)
            lyric_info = lyric_v1(music_id, cookies)

            if not song_info or 'songs' not in song_info or not song_info['songs']:
                return APIResponse.error("未找到歌曲信息", 404)

            song_data = song_info['songs'][0]

            response_data = {
                'id': music_id,
                'name': song_data.get('name', ''),
                'ar_name': ', '.join(artist['name'] for artist in song_data.get('ar', [])),
                'al_name': song_data.get('al', {}).get('name', ''),
                'pic': song_data.get('al', {}).get('picUrl', ''),
                'level': level,
                'lyric': lyric_info.get('lrc', {}).get('lyric', '') if lyric_info else '',
                'tlyric': lyric_info.get('tlyric', {}).get('lyric', '') if lyric_info else ''
            }

            if url_info and url_info.get('data') and len(url_info['data']) > 0:
                url_data = url_info['data'][0]
                response_data.update({
                    'url': url_data.get('url', ''),
                    'size': api_service._format_file_size(url_data.get('size', 0)),
                    'level': url_data.get('level', level)
                })
            else:
                response_data.update({
                    'url': '',
                    'size': '获取失败'
                })
            
            return APIResponse.success(response_data, "获取歌曲信息成功")
            
    except APIException as e:
        api_service.logger.error(f"API调用失败: {e}")
        return APIResponse.error(f"API调用失败: {str(e)}", 500)
    except Exception as e:
        api_service.logger.error(f"获取歌曲信息异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"服务器错误: {str(e)}", 500)


@app.route('/search', methods=['GET', 'POST'])
@app.route('/Search', methods=['GET', 'POST'])
def search_music_api():
    try:
        data = api_service._safe_get_request_data()
        keyword = data.get('keyword') or data.get('keywords') or data.get('q')
        limit = min(int(data.get('limit', 30)), 100)

        validation_error = api_service._validate_request_params({'keyword': keyword})
        if validation_error:
            return validation_error

        cookies = api_service._get_cookies()
        result = search_music(keyword, cookies, limit)

        # 以最高音质探测一次，服务端会按账号权限自动降级
        probes = {}
        if result:
            probes = api_service._probe_play_qualities([song['id'] for song in result], cookies)

        if result:
            for song in result:
                if 'artists' in song:
                    song['artist_string'] = song['artists']
                play_quality, playable_qualities = api_service._build_play_qualities(song['id'], probes)
                song['play_quality'] = play_quality
                song['qualities'] = playable_qualities
        
        return APIResponse.success(result, "搜索完成")
        
    except ValueError as e:
        return APIResponse.error(f"参数格式错误: {str(e)}")
    except Exception as e:
        api_service.logger.error(f"搜索音乐异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"搜索失败: {str(e)}", 500)


@app.route('/playlist', methods=['GET', 'POST'])
@app.route('/Playlist', methods=['GET', 'POST'])
def get_playlist():
    try:
        data = api_service._safe_get_request_data()
        playlist_id = data.get('id')

        validation_error = api_service._validate_request_params({'playlist_id': playlist_id})
        if validation_error:
            return validation_error

        cookies = api_service._get_cookies()
        result = playlist_detail(playlist_id, cookies)

        response_data = {
            'status': 'success',
            'playlist': result
        }
        
        return APIResponse.success(response_data, "获取歌单详情成功")
        
    except Exception as e:
        api_service.logger.error(f"获取歌单异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取歌单失败: {str(e)}", 500)


@app.route('/album', methods=['GET', 'POST'])
@app.route('/Album', methods=['GET', 'POST'])
def get_album():
    try:
        data = api_service._safe_get_request_data()
        album_id = data.get('id')

        validation_error = api_service._validate_request_params({'album_id': album_id})
        if validation_error:
            return validation_error

        cookies = api_service._get_cookies()
        result = album_detail(album_id, cookies)

        response_data = {
            'status': 200,
            'album': result
        }
        
        return APIResponse.success(response_data, "获取专辑详情成功")
        
    except Exception as e:
        api_service.logger.error(f"获取专辑异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"获取专辑失败: {str(e)}", 500)


@app.route('/download', methods=['GET', 'POST'])
@app.route('/Download', methods=['GET', 'POST'])
def download_music_api():
    try:
        data = api_service._safe_get_request_data()
        music_id = data.get('id')
        quality = data.get('quality', 'lossless')
        return_format = data.get('format', 'file')
        strict = str(data.get('strict', '')).lower() in ('1', 'true', 'yes')

        validation_error = api_service._validate_request_params({'music_id': music_id})
        if validation_error:
            return validation_error

        valid_qualities = ['standard', 'exhigh', 'lossless']
        if quality not in valid_qualities:
            return APIResponse.error(f"无效的音质参数，支持: {', '.join(valid_qualities)}")

        if return_format not in ['file', 'json']:
            return APIResponse.error("返回格式只支持 'file' 或 'json'")

        music_id = api_service._extract_music_id(music_id)
        cookies = api_service._get_cookies()

        song_info = name_v1(music_id)
        if not song_info or 'songs' not in song_info or not song_info['songs']:
            return APIResponse.error("未找到音乐信息", 404)

        url_info = url_v1(music_id, quality, cookies)
        if not url_info or 'data' not in url_info or not url_info['data'] or not url_info['data'][0].get('url'):
            return APIResponse.error("无法获取音乐下载链接，可能是版权限制或音质不支持", 404)

        song_data = song_info['songs'][0]
        url_data = url_info['data'][0]

        # 严格模式下拒绝降级文件
        actual_level = url_data.get('level') or ''
        if strict and actual_level != quality:
            actual_name = api_service._get_quality_display_name(actual_level) if actual_level else '不可播放'
            return APIResponse.error(
                f"当前账号暂不支持「{api_service._get_quality_display_name(quality)}」，实际可获取：{actual_name}",
                409
            )
        
        music_info = {
            'id': music_id,
            'name': song_data['name'],
            'artist_string': ', '.join(artist['name'] for artist in song_data['ar']),
            'album': song_data['al']['name'],
            'pic_url': song_data['al']['picUrl'],
            'file_type': url_data['type'],
            'file_size': url_data['size'],
            'duration': song_data.get('dt', 0),
            'download_url': url_data['url']
        }
        
        safe_name = ''.join(c for c in music_info['name'] if c not in r'<>:"/\|?*').strip(' .')
        if not safe_name:
            safe_name = f"music_{music_id}"
        filename = f"{safe_name}.{music_info['file_type']}"
        
        file_path = api_service.downloads_path / filename

        if file_path.exists():
            api_service.logger.info(f"文件已存在: {filename}")
        else:
            try:
                download_result = api_service.downloader.download_music_file(
                    music_id, quality, cookies
                )
                
                if not download_result.success:
                    return APIResponse.error(f"下载失败: {download_result.error_message}", 500)
                
                file_path = Path(download_result.file_path)
                api_service.logger.info(f"下载完成: {filename}")
                
            except DownloadException as e:
                api_service.logger.error(f"下载异常: {e}")
                return APIResponse.error(f"下载失败: {str(e)}", 500)

        if return_format == 'json':
            response_data = {
                'music_id': music_id,
                'name': music_info['name'],
                'artist': music_info['artist_string'],
                'album': music_info['album'],
                'quality': quality,
                'quality_name': api_service._get_quality_display_name(quality),
                'file_type': music_info['file_type'],
                'file_size': music_info['file_size'],
                'file_size_formatted': api_service._format_file_size(music_info['file_size']),
                'file_path': str(file_path.absolute()),
                'filename': filename,
                'duration': music_info['duration']
            }
            return APIResponse.success(response_data, "下载完成")
        else:
            if not file_path.exists():
                return APIResponse.error("文件不存在", 404)
            
            try:
                response = send_file(
                    str(file_path),
                    as_attachment=True,
                    download_name=filename,
                    mimetype=f"audio/{music_info['file_type']}"
                )
                response.headers['X-Download-Filename'] = quote(filename, safe='')
                return response
            except Exception as e:
                api_service.logger.error(f"发送文件失败: {e}")
                return APIResponse.error(f"文件发送失败: {str(e)}", 500)
            
    except Exception as e:
        api_service.logger.error(f"下载音乐异常: {e}\n{traceback.format_exc()}")
        return APIResponse.error(f"下载异常: {str(e)}", 500)


@app.route('/api/info', methods=['GET'])
def api_info():
    try:
        info = {
            'name': '网易云音乐API服务',
            'version': '2.0.0',
            'description': '提供网易云音乐相关API服务',
            'endpoints': {
                '/health': 'GET - 健康检查',
                '/song': 'GET/POST - 获取歌曲信息',
                '/search': 'GET/POST - 搜索音乐',
                '/playlist': 'GET/POST - 获取歌单详情',
                '/album': 'GET/POST - 获取专辑详情',
                '/download': 'GET/POST - 下载音乐',
                '/api/auth/status': 'GET - 当前登录状态',
                '/api/login/qr': 'POST - 创建扫码登录二维码',
                '/api/login/qr/poll': 'GET - 轮询扫码状态',
                '/api/auth/logout': 'POST - 退出登录',
                '/api/info': 'GET - API信息'
            },
            'supported_qualities': ['standard', 'exhigh', 'lossless'],
            'config': {
                'downloads_dir': str(api_service.downloads_path.absolute()),
                'max_file_size': f"{config.max_file_size // (1024*1024)}MB",
                'request_timeout': f"{config.request_timeout}s"
            }
        }
        
        return APIResponse.success(info, "API信息获取成功")
        
    except Exception as e:
        api_service.logger.error(f"获取API信息异常: {e}")
        return APIResponse.error(f"获取API信息失败: {str(e)}", 500)


def _browser_url() -> str:
    host = '127.0.0.1' if config.host in ('0.0.0.0', '::') else config.host
    return f'http://{host}:{config.port}/'


def _open_browser_when_ready(url: str, timeout: float = 10.0) -> None:
    host = '127.0.0.1' if config.host in ('0.0.0.0', '::') else config.host
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, config.port), timeout=0.5):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.15)
    api_service.logger.warning("服务未在预期时间内启动，未自动打开浏览器")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='网易云音乐本地服务')
    parser.add_argument(
        '-o', '--open', '--open-browser',
        dest='open_browser',
        action='store_true',
        help='启动后自动打开浏览器',
    )
    return parser.parse_args()


def start_api_server(open_browser: bool = False):
    url = _browser_url()
    print(f"服务地址: {url}")
    print(f"下载目录: {api_service.downloads_path.absolute()}")

    if open_browser and (not config.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true'):
        threading.Thread(
            target=_open_browser_when_ready,
            args=(url,),
            daemon=True,
        ).start()

    try:
        app.run(
            host=config.host,
            port=config.port,
            debug=config.debug,
            threaded=True
        )
    except KeyboardInterrupt:
        print("\n服务已停止")
    except Exception as e:
        api_service.logger.error(f"启动服务失败: {e}")
        sys.exit(1)


if __name__ == '__main__':
    start_api_server(open_browser=parse_args().open_browser)

