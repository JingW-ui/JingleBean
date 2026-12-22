# JingleBean

> 慢慢说，但坚持说英文。

**JingleBean** 是一个面向 **B2–C1** 学习者的中英双语英文播客，也是一套可复用的播客生产工具包。

这个仓库同时记录两件事：

1. **节目本身**：每期节目的成片、封面、简介与发布记录；
2. **制作方法**：把一篇英文短文做成约 10 分钟精讲播客的全套脚本、规范、配置模板和品牌资产。

## 内容形式

- **时长**：约 10 分钟（通勤路上刚好听完一期）
- **结构**：片头冷开场 → 全英文逐词高亮朗读 → 转场 → 十个长难句逐句精讲 → 片尾
- **难点友好**：英文原句慢读 + 中文讲解 + 重点片段重读 + 五个句型速记
- **适用水平**：B2–C1
- **更新节奏**：每晚 20:00 更新（B 站）

## 仓库怎么用

| 目录 / 文件 | 用途 |
|---|---|
| `规范/` | 三份核心规范：从短文到成片总流程、封面规范、B 站发布 SOP |
| `*.py` | 生产脚本：TTS 合成、逐词高亮帧渲染、精讲卡片、片头片尾、转场、总合成、封面生成 |
| `复用资产/` | 品牌 Logo、片头/片尾/转场视频、片头曲/片尾曲、合集封面、示例封面与画面 |
| `示例配置/`、`episode.example.json`、`cover_config.example.json` | 下一期可以直接复制改写的配置样例 |
| `releases/` | 每期 GitHub Release 的简介、发布说明与封面归档 |
| `封面输出/` | 新一期封面的默认输出目录 |
| `audio_brand/` | 已预热片头曲、片尾曲，供片头片尾脚本直接使用 |

### 为什么成片放 Release，而片头/片尾/转场放仓库？

- **成片视频**（每期约 25–30 MB）放在 **GitHub Releases**：不把大二进制文件塞进 Git 历史，同时让每一期拥有独立下载链接、简介和封面。
- **片头、片尾、转场 3 个视频以及音乐、Logo 等复用资产**放在仓库 `复用资产/`：它们体积小、跨期不变、和脚本强关联，跟着源码一起克隆即可使用，不需要每次去 Release 里翻找。
- 每期的 **封面** 同时出现在 Release 附件与 `releases/` 的发布说明中，方便预览和复用。

## 已发布期数

| 期数 | 标题 | 英文原题 | 发布 |
|---|---|---|---|
| EP.01 | 【全英播客 B2 /C1】2027 真需要一个“全新的你”吗？ | *A Softer Start to the 2027 Reset* | [Release ep01](https://github.com/JingW-ui/JingleBean/releases/tag/ep01) · [B 站](https://www.bilibili.com/video/BV1bTUfzpEf4/) |

## 做下一期

```bash
git clone https://github.com/JingW-ui/JingleBean.git "第02期-<slug>"
cd "第02期-<slug>"
export TTS_API_KEY="..."   # 豆包 TTS 3.0
```

然后按 [`规范/00-从短文到成片-总流程.md`](规范/00-从短文到成片-总流程.md) 操作，核心步骤：

1. 改 `episode.json`（片头钩子、标题、期号；TTS 里的数字写成英文单词）；
2. 准备 `script.json`、`chunks.json`、`part2_script.json`（可参考 `示例配置/`）；
3. 依次运行 Part 1、Part 2、转场、总合成脚本；
4. 用 `make_cover.py --config cover_config.json` 生成居中封面；
5. 按 [`规范/02-B站发布规范.md`](规范/02-B站发布规范.md) 发布 B 站，并在 GitHub 创建 `epXX` tag 的 Release，上传成片与封面。

## Release 约定

- tag：`ep01`、`ep02`……与期数一一对应；
- title：`EP.01｜中文标题`；
- 正文：`releases/EP01.md` 中的本期简介、内容概览与制作说明；
- 附件：最终成片 `.mp4`、定稿封面 `.png`（可选 SRT）；单期视频不再重复提交进 Git。

## 制作声明

本播客的视频、封面与发布流程由豆包全程参与制作与发布；文字素材来自公开文章，仅供英语学习使用。

## License

MIT License © 2026 JingW-ui。详见 [LICENSE](LICENSE)。
