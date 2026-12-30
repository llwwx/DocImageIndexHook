<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

<p align="center"><img src="assets/banner.zh-CN.svg" alt="只用 git add -N 标记的 plot.svg 仍缺少可提交内容。" width="960"></p>

<h1 align="center">DocImageIndexHook</h1>

<p align="center"><strong>提交前检查 Markdown 真正会带上的图片。</strong></p>

**一分钟检查新检出的仓库** · 需要 Git。检查两份 README 里的八处图片引用，包括 HTML 横幅。命令只读暂存区，不修改它。

```bash
python docimageindexhook.py --root . --summary
```

```text
PASS  checked=8  errors=0
```

此计数对应当前仓库。图片仅保存在磁盘而未暂存时，检查仍会失败。远程 URL 会被跳过。

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.11+ · 运行依赖 0 · 版本 0.1.0 · Ruff 0.17.8 · 许可 0BSD" width="531"></p>

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

## 为什么使用 DocImageIndexHook

开发者暂存了 Markdown 页面，却忘了暂存 SVG。本地预览看起来正常，新检出的仓库却会缺图。直接读取暂存区里的文档和目标文件，就能复查下一次提交的内容。

- 图片只存在于工作区。
- 损坏的 SVG 已暂存，修复只留在本地。
- 链接中的空格或相对目录让目标路径发生偏差。

![完整暂存后即使再删除工作树文件，暂存内容依然存在。](assets/concept.zh-CN.svg)

## 快速开始

在仓库根目录运行，使用 Python 3.11+ · 仅需标准库。

需要 Git。请在尚无 `sample-repo` 的目录中运行。最后一条命令预期退出 `1`。图片仍在磁盘上，但移出暂存区后只执行了 `git add -N`，下一次普通提交会缺图。

```bash
python -m pip install .
git init -q sample-repo
python -c "from pathlib import Path; p = Path('sample-repo'); (p / 'README.md').write_text(chr(33) + '[plot](plot.svg)'); (p / 'plot.svg').write_text('<svg/>')"
git -C sample-repo add README.md plot.svg
docimageindexhook --root sample-repo --summary
git -C sample-repo update-index --force-remove plot.svg
git -C sample-repo add -N plot.svg
docimageindexhook --root sample-repo --json
```

![意向添加时发现一处缺失，正式暂存后通过。本项目两份 README 共检查八处图片。](assets/demo.zh-CN.svg)

原始示例见[集成记录](examples/integration-receipt.json)。

## 集成方式

`git diff --cached --ita-invisible-in-index <empty-tree-id> --` 以空树为基准，列出下一次普通提交会保留的文件。它包含未变动的已跟踪文件，排除仅登记添加意向的路径，首次提交前也能使用。工具读取 Markdown 对象、跳过围栏代码块，并从当前文档目录解析本地图片路径。若目标为 SVG，还会解析暂存的 XML 并检查根元素。

```python
from docimageindexhook import check
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    subprocess.run(["git", "init", "-q", tmp], check=True)
    (root / "README.md").write_text("![plot](plot.svg)", encoding="utf-8")
    subprocess.run(["git", "-C", tmp, "add", "README.md"], check=True)
    assert check(root)["errors"][0]["target"] == "plot.svg"
    (root / "plot.svg").write_text("<svg/>", encoding="utf-8")
    subprocess.run(["git", "-C", tmp, "add", "-N", "plot.svg"], check=True)
    assert check(root)["errors"][0]["error"] == "missing staged target"
    subprocess.run(["git", "-C", tmp, "add", "plot.svg"], check=True)
    (root / "plot.svg").unlink()
    assert check(root) == {"checked": 1, "errors": []}
```

工作区里修改或删除图片不会改变已暂存的版本。用 `git add plot.svg` 暂存实际内容。真正暂存的零字节 PNG 通过路径检查，工具不解码像素。零字节 SVG 无法通过 XML 检查。

先检查 [hooks/pre-commit](hooks/pre-commit)，将命令合入现有钩子，确保钩子的 PATH 能找到已安装的命令。可从源码运行 `python docimageindexhook.py --root sample-repo`。

安装完成后，可在工作流中加入这一步。

```yaml
- name: Check committed image targets
  run: python -m docimageindexhook --root . --summary
```

### 跟踪共享图片引用

```markdown
![Architecture][plot]
[plot]: <assets/concept.svg> "Architecture"
<img src="assets/banner.svg" alt="Overview">
```

定义可放在引用之前或之后。支持完整、折叠和已有定义的快捷引用。标签忽略大小写并折叠连续空白，重复时取首次定义。显式引用缺少定义时，报告会给出图片所在行和规范化标签。一次检查中同一 SVG 验证通过后会复用结果，每处引用仍单独计数。

## 输入与输出

| 字段 | 约束与含义 |
|---|---|
| `--root` | Git 仓库根目录，默认为当前目录。 |
| `.md, .markdown` | UTF-8 常规文件。读取的每份 Markdown 或 SVG 最多 5,000,000 字节。 |
| `target` | 识别 Markdown 行内与引用式图片及单行 HTML `img src`。跳过远端和纯片段链接。 |
| `checked, errors` | 统计引用次数，尽可能列出文档、行号、解析后的目标和具体原因。 |

```json
{
  "checked": 1,
  "errors": [
    {
      "doc": "README.md",
      "line": 1,
      "target": "plot.svg",
      "error": "missing staged target"
    }
  ]
}
```

## 命令行参考

| 参数 | 作用 |
|---|---|
| `--root DIR` | 读取指定仓库暂存区。 |
| `--summary` | 单行显示引用数与错误数。 |
| `--json` | 输出完整报告，默认为该格式。 |
| `--version` | 显示版本号。 |
| `-h, --help` | 查看参数和用法。 |

| 退出码 | 含义 |
|---|---|
| `0` | 未发现问题。 |
| `1` | 存在需要复查的暂存文档或图片。 |
| `2` | 调用方式错误、Git 失败或输入不可读。 |

## 适用范围与限制

支持单行定义、行内代码和围栏代码块。不解析多行 HTML、`srcset`、嵌套链接或完整 Markdown 语法。SVG 检查拒绝 DTD 和实体声明，无法判断画面是否正确或保证渲染安全。

## 开发与验证

请在独立环境中运行，并确保 `dist/` 为空。[CI](.github/workflows/ci.yml) 覆盖 Linux、Windows 和 macOS 上的 Python 3.11、3.12。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

上面的 wheel 通配符适用于 Bash。在 PowerShell 中请填写生成的 wheel 文件完整路径。

[贡献说明](CONTRIBUTING.md) · [变更记录](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/DocImageIndexHook/actions/workflows/ci.yml)

## 许可证

[0BSD](LICENSE)
