# 测试数据

用于本地功能验收的可重复测试素材，不进入发布包。

## 生成

```powershell
python scripts/generate-testdata.py
```

默认输出到 `D:\Data\SourceManager\testdata`，也可传入目标目录。脚本会生成：

- 图片：JPEG/PNG/GIF，含 4K/竖图/方图
- 视频：H.264 双音轨、HEVC 10bit、AV1 720p，带不同分辨率/时长/码率
- 音频：MP3（内嵌封面 + LRC）、FLAC、WAV
- 小说：EPUB（封面/目录）、PDF、TXT
- 漫画：页目录、CBZ
- 游戏：启动脚本、存档目录
- 模型：glTF、OBJ、STL
- AV：`SSIS-001`、`IPX-999` 目录，用于真实刮削
- 工作目录：文件树样例

生成后同目录会写 `manifest.json`，记录分组、文件路径和建议标签。

## 导入

先启动后端，再执行：

```powershell
python scripts/import-testdata.py --base-url http://127.0.0.1:8765
```

脚本按 `manifest.json` 分组依次走真实导入 API，轮询任务完成；`av` 分组会先建刮削预检再导入，`work_directory` 会直接登记工作目录。重复导入时，图片按内容哈希去重，其余资源按路径去重。

导入完成后会在库中增加 `test-data` 标签，便于筛选和清理。

## 真实刮削

已用上述素材验证：

- 小说：Open Library 搜索 “The Little Prince”
- 视频：Bilibili 搜索 “Inception”
- AV：JavBus 搜索 `SSIS-001`、`IPX-999`

外部源需要可用网络；JavBus 在部分网络下需要代理或 Cookie，接口会返回明确错误，不会写入半成品元数据。

## 注意

- 测试数据默认放在数据根目录下的 `testdata`，不提交到仓库。
- 重新生成素材不会自动清空已有资源；需要干净库时请换一个数据目录或恢复备份。
- 生成脚本仅依赖 Python 标准库和系统 PATH 中的 `ffmpeg`/`ffprobe`。
