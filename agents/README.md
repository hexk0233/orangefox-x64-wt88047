# agents/ — 智能体项目槽位

本目录给**每个智能体/项目**留一个独立位置，互不干扰。新项目从这里开，不要往根目录、`ci/`、`device/`、`dts/`、`cam/` 里混放。

## 槽位表

| 槽位 | 项目 | 入口 | 产物前缀 | 状态 |
|---|---|---|---|---|
| `agents/camera/`（B） | 相机修复 wt88047 | `.github/workflows/build-atomic-shim.yml`、`cam/` | `libcameraservice.so`、`hdrtool-apk` | 进行中 |
| `agents/ksu310/`（C） | KSU 3.10 非 GKI | `ci/`、`ksu*.yml` | `ksu2-*`、`result-*` | 实验 |
| `agents/kernel44/`（D） | 4.4 内核移植 | `dts/msm8916-wt88047-44*.dts`、`fix44/` | `out-44-*` | 实验 |
| `agents/kernel49/`（E） | 4.9 内核移植 | `dts/*-p1..p8.dts`、`build-4.9.yml` | `spike-49-*` | 实验 |
| `agents/ofox/`（A） | OrangeFox recovery | `device/wingtech/`、`build.yml` | `wt88047_*`、`fox_*` | 可用 |
| `agents/_template/` | 新项目模板 | — | — | 模板 |

> 表中“入口”是现有文件的位置；槽位目录只是登记位，**不要求把已有文件搬进来**（移动会破坏别人写死的路径）。

## 新项目占位步骤

1. `mkdir -p agents/<名字> && cp agents/_template/* agents/<名字>/`
2. 填 `README.md`（项目说明）、`TASKS.md`（待办）、`NOTES.md`（踩坑）、`RESOURCES.md`（外链，**不放 token**）。
3. 工作流新增 `.github/workflows/<名字>-<动作>.yml`，**必须** `on: workflow_dispatch`；artifact 名以 `<名字>-` 开头。
4. 在 `AGENTS.md` 第 1 节或本表补一行登记（改表请只动自己那一行）。
5. 提交：`<名字>: <一句话>`；不要删/移别人的文件。

## 槽位约定

- 一个槽位只属于一个项目；要复用开新槽。
- 共享根文件（`README.md`、`dis.txt` 等）按 `AGENTS.md` 的区号归属，不属任何槽位。
- 跑完的构建把关键结果写进自己槽位的 `NOTES.md`；大文件走 artifact，不进 git。
