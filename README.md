# QQMusic Audio Converter

一个独立的本地命令行工具，用于把 QQ 音乐加密音频转换成标准音频文件。

它支持：

- `.mflac` / `.mgg` / `.qmc*` 的 footer 解析；
- 从正在运行且已登录的 QQMusic.exe 中提取会话 cookie；
- 向 QQ 音乐接口请求每首歌的 eKey，并缓存到本机；
- QMC2 解密输出标准 FLAC/OGG/MP3/M4A；
- 如果本机安装了 `ffmpeg`，可继续转成 `mp3`、`wav`、`m4a`、`ogg`、`opus`、`flac`。

默认不会写入封面图，也不会改写元数据。

## 安装

最简单的方式是不安装，直接在项目目录中执行：

```powershell
python qmac.py --help
```

也可以安装成命令行工具。离线环境推荐：

```powershell
python setup.py develop
```

如果网络和构建依赖完整，也可以用：

```powershell
python -m pip install -e . --no-build-isolation
```

安装后会得到两个等价命令：

```powershell
qmac --help
qqmusic-convert --help
```

也可以不安装，直接运行：

```powershell
python -m qqmusic_audio_converter --help
```

## 使用

先打开 QQ 音乐客户端，并确保账号已登录且有对应歌曲权限，然后运行：

```powershell
qmac auth
```

检查文件信息：

```powershell
qmac inspect "C:\Users\你\Music\VipSongsDownload\歌曲.mflac"
```

转换单个文件：

```powershell
qmac convert "C:\Users\你\Music\VipSongsDownload\歌曲.mflac" -o converted
```

转换目录：

```powershell
qmac convert "C:\Users\你\Music\VipSongsDownload" -o converted
```

如果已安装 ffmpeg，可以直接转成 MP3：

```powershell
qmac convert "C:\Users\你\Music\VipSongsDownload\歌曲.mflac" -o converted --to mp3
```

普通音频也可以用 ffmpeg 转码：

```powershell
qmac convert ".\song.flac" -o converted --to mp3
```

## 配置和缓存

默认配置目录：

- Windows: `%APPDATA%\qqmusic-audio-converter`
- 其他系统: `~/.config/qqmusic-audio-converter`

可以用环境变量覆盖：

```powershell
$env:QMAC_CONFIG_DIR="D:\private\qmac"
```

工具不会在命令输出中打印 cookie 或 eKey，只显示长度和状态。

## 命令

```text
qmac auth
qmac inspect <file-or-dir>
qmac convert <file-or-dir> [-o output] [--to same|flac|mp3|wav|m4a|ogg|opus]
qmac doctor
```

## 说明

本工具基于并内置了 Sophomoresty/qmdec 的 QMC2 相关实现，包括 QQMusic 进程 auth、TEA key derivation、MapCipher 和 RC4 cipher。当前项目额外修正了 `musicex` footer 中 `AIM*.mflac` 文件名请求 eKey 的场景。
