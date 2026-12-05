# 网易云音乐无损解析

# [Demo演示](https://www.163d.cc.cd)

![alt text](image.png)

## 项目简介

基于 [Netease_url](https://github.com/Suxiaoqinx/Netease_url) 

一个网易云音乐解析工具，支持歌曲解析、BPM|调性|响度分析、不同音质的下载（实际可用音质取决于登录账号的会员权限）

### 音质支持

- `standard`：标准音质（128kbps）
- `exhigh`：极高音质（320kbps）
- `lossless`：无损音质（48kHz/16bit）

> 实测无损以上的音质都是假的，更离谱的是某些音质档位像是做了reamp一样，怀疑是挂了个空间类效果器或者又过了一遍预制母带，纯纯负优化

### 技术栈

- **后端**：Flask + Python
- **前端**：Vue 3 + Vite + Tailwind CSS
- **音频分析**：essentia.js（BPM / 调性 / 响度）

---

## 🚀 快速开始

### 环境要求

- Python 3.9+
- Node.js 20.19+
- 网易云音乐黑胶会员

### 1. 安装依赖并构建

```bash
pip install -r requirements.txt
```

```bash
npm install
npm run build
```

> 开发环境 `npm run dev`

### 2. 启动服务

```bash
python main.py
python main.py -o    # 启动后自动打开浏览器
```

### [API 接口文档.md](./API.md)

---

## 📌 注意事项

- 请遵守网易云音乐平台的服务条款，本项目仅用于个人学习用途
