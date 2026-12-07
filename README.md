# 网易云音乐下载器

# [在线体验](https://www.163d.cc.cd)

![alt text](image.png)

# ☁️ 项目简介

感谢原项目 [Netease_url](https://github.com/Suxiaoqinx/Netease_url) 

原项目的在线站点已经不再开放，本项目开发了前端页面，并修改了部分后端代码

**新特性：将下载和编码转移到了前端，后端只负责解析，加快了客户端的下载速度**

# 📖 使用说明

点击左上角扫码登录网易云音乐的账号，登录账号之后将会用你账号的 cookie 来解析，实际可用音质取决于你登录账号的会员权限

搜索结果可以点击播放来预览音频，点击右侧的按钮即可下载对应音质的文件

点击歌曲条目可以查看歌曲的详情，并自动分析歌曲的 BPM|调性|响度 

> 下载和分析都在前端进行，不经过服务器，速度取决于客户端的网速



# 🛠️ 开发

## 环境要求

- Python 3.9+
- Node.js 20.19+
- 网易云音乐黑胶会员

## 1. 安装依赖并构建

```bash
pip install -r requirements.txt
```

```bash
npm install
npm run build
```

> vite 开发环境 `npm run dev`

## 2. 启动服务

```bash
python main.py
python main.py -o    # 启动后自动打开浏览器
```

## [API 接口文档.md](./API.md)

---

# 📌 注意事项

- 请遵守网易云音乐平台的服务条款，本项目仅用于个人学习用途
