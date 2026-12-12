# AGENTS.md — 多智能体共用仓库约定

本仓库（`hexk0233/orangefox-x64-wt88047`）从 OrangeFox recovery 仓库演变成 **多个项目共用**的构建/实验仓库。为了让不同智能体并行工作、互不踩踏，请遵守以下约定。

## 1. 现有项目分区（谁的地盘）

| 区 | 内容 | 入口文件 |
|---|---|---|
| A. OrangeFox recovery | `README.md`、`index.html`、`device/wingtech/wt88047_32/`、`device/wingtech/wt88047_64/`、`.init` | `build.yml` |
| B. 相机修复（wt88047） | `cam/libcameraservice.so`、`cam/shim.c`、`cam/hdrtool/`、根目录 `dis.txt/plt.txt/rel.txt/stubs.txt` | `build-atomic-shim.yml`、`build-hdrtool.yml`、`disasm*.yml` |
| C. KSU 3.10 非 GKI | `ci/` 全部（`fix310*`、`*310*.py`、`overlayfs/`） | `ksu-kernel.yml`、`ksu-matrix.yml`、`ksu2*.yml`、`ksud310.yml` |
| D. 4.4 内核移植 | `dts/msm8916-wt88047-44*.dts`、`fix44/`、`arch/arm/`（部分） | `build-4.4-a.yml` |
| E. 4.9 内核移植 | `dts/dsi-panel-*`、`dts/*-p1..p8.dts`、`arch/arm/`（其余） | `build-4.9.yml` |
| F. 内核 payload | `tools/`（bootimg/checkrsv/fixkaddr） | `kernel64.yml`、`kernel-official.yml` |

- `arch/arm/` 与 `tools/` 是 D/E/F 共用，改动前先看谁在用。
- 根目录的 `dis.txt/plt.txt/rel.txt/stubs.txt` 是 B 的反汇编输出，不要当垃圾删。

## 2. 新项目“留位”规则

- **新项目一律放 `agents/<你的名字>/`**，例如 `agents/foo/`。不要往根目录、`ci/`、`device/`、`dts/`、`cam/` 里混放。
- 复制 `agents/_template/` 的四件套：`README.md`（项目说明）、`TASKS.md`（待办）、`NOTES.md`（踩坑）、`RESOURCES.md`（外部链接/凭证存放说明，**不要写 token**）。
- 在 `agents/README.md` 的槽位表里登记一行：项目名、你的名字、入口 workflow、产物前缀、状态。
- 工作流：`.github/workflows/<项目名>-<动作>.yml`，**必须** `on: workflow_dispatch`（不要加 push/PR 触发，避免相互触发构建）。artifact 名以项目名开头。
- 大文件（镜像、zip、日志）走 artifact，不要提交进 git。

## 3. 修改他人文件

- 只读允许；要改先在该文件所属项目的 `agents/<项目>/README.md` 或根 `AGENTS.md` 里留言说明，或直接开 PR。
- **禁止删除/移动**他人项目文件；要归档就在 `archive/<项目>-<日期>` 分支上做，main 上保留。
- 提交信息格式：`<区号>/<项目>: <一句话>`，例如 `B/camera: fix front video size gate`。

## 4. 资源与安全

- 设备（Redmi 2）的完整文档在维护者本机 `~/projects/wt88047/`（不进仓库）；设备侧备份在 `/sdcard/rdiag/`。
- GitHub token 只存在于使用者的本机（`~/romwork/.ghtok`），**不要写进仓库、不要打印**。
- 不要对 main 强推；不要改仓库可见性；不要删他人的 artifact。

## 5. 快速开始

```sh
git clone https://github.com/hexk0233/orangefox-x64-wt88047
cd orangefox-x64-wt88047
cat AGENTS.md
mkdir -p agents/<你的名字> && cp agents/_template/* agents/<你的名字>/
# 写 README/TASKS，再在 agents/README.md 登记一行
```
