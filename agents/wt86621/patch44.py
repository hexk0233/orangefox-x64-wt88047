import os
#!/usr/bin/env python3
# Patch 4.4 kernel for old 3.10/5.1 vendor libQSEEComAPI ioctl ABI + netfilter NAT
import sys

p = 'kernel/include/uapi/linux/qseecom.h'
s = open(p).read()
if 'qseecom_load_img_req_legacy' not in s:
    anchor = 'struct qseecom_set_sb_mem_param_req {'
    assert anchor in s, 'header anchor missing'
    legacy = (
        'struct qseecom_load_img_req_legacy {\n'
        '\tuint32_t mdt_len;\n'
        '\tuint32_t img_len;\n'
        '\tint32_t  ifd_data_fd;\n'
        '\tchar     img_name[32];\n'
        '\tint app_id;\n'
        '};\n\n'
        'struct qseecom_qseos_app_load_query_legacy {\n'
        '\tchar app_name[32];\n'
        '\tint app_id;\n'
        '};\n\n'
    )
    s = s.replace(anchor, legacy + anchor, 1)
    bs = chr(92)
    macro = '#define QSEECOM_IOCTL_APP_LOADED_QUERY_REQ ' + bs + '\n\t_IOWR(QSEECOM_IOC_MAGIC, 15, struct qseecom_qseos_app_load_query)\n'
    assert macro in s, 'macro anchor missing'
    add = (
        '#define QSEECOM_IOCTL_LOAD_APP_REQ_LEGACY ' + bs + '\n'
        '\t_IOWR(QSEECOM_IOC_MAGIC, 7, struct qseecom_load_img_req_legacy)\n\n'
        '#define QSEECOM_IOCTL_APP_LOADED_QUERY_REQ_LEGACY ' + bs + '\n'
        '\t_IOWR(QSEECOM_IOC_MAGIC, 15, struct qseecom_qseos_app_load_query_legacy)\n'
    )
    s = s.replace(macro, macro + '\n' + add, 1)
    open(p, 'w').write(s)
    print('patched header')

p = 'kernel/drivers/misc/qseecom.c'
s = open(p).read()
if 'qseecom_legacy_abi' not in s:
    old = 'static int qseecom_load_app(struct qseecom_dev_handle *data, void __user *argp)\n{\n'
    new = ('/* qseecom_legacy_abi: compat old 36/48-byte ioctl structs */\n'
           'static int qseecom_load_app(struct qseecom_dev_handle *data, void __user *argp, bool legacy)\n{\n'
           '\tstruct qseecom_load_img_req_legacy legacy_req;\n')
    assert old in s, 'load_app sig missing'
    s = s.replace(old, new, 1)

    old = ('\t/* Copy the relevant information needed for loading the image */\n'
           '\tif (copy_from_user(&load_img_req,\n'
           '\t\t\t\t(void __user *)argp,\n'
           '\t\t\t\tsizeof(struct qseecom_load_img_req))) {\n'
           '\t\tpr_err("copy_from_user failed\\n");\n'
           '\t\treturn -EFAULT;\n'
           '\t}\n')
    new = ('\t/* Copy the relevant information needed for loading the image */\n'
           '\tmemset(&load_img_req, 0, sizeof(load_img_req));\n'
           '\tif (legacy) {\n'
           '\t\tif (copy_from_user(&legacy_req, (void __user *)argp,\n'
           '\t\t\t\t\tsizeof(legacy_req))) {\n'
           '\t\t\tpr_err("copy_from_user failed\\n");\n'
           '\t\t\treturn -EFAULT;\n'
           '\t\t}\n'
           '\t\tload_img_req.mdt_len = legacy_req.mdt_len;\n'
           '\t\tload_img_req.img_len = legacy_req.img_len;\n'
           '\t\tload_img_req.ifd_data_fd = legacy_req.ifd_data_fd;\n'
           '\t\tmemcpy(load_img_req.img_name, legacy_req.img_name,\n'
           '\t\t\t\t\tsizeof(legacy_req.img_name));\n'
           '\t\tload_img_req.app_arch = ELFCLASS32;\n'
           '\t} else if (copy_from_user(&load_img_req,\n'
           '\t\t\t\t(void __user *)argp,\n'
           '\t\t\t\tsizeof(struct qseecom_load_img_req))) {\n'
           '\t\tpr_err("copy_from_user failed\\n");\n'
           '\t\treturn -EFAULT;\n'
           '\t}\n')
    assert old in s, 'load_app copy block missing'
    s = s.replace(old, new, 1)

    old = ('\tload_img_req.app_id = app_id;\n'
           '\tif (copy_to_user(argp, &load_img_req, sizeof(load_img_req))) {\n'
           '\t\tpr_err("copy_to_user failed\\n");\n'
           '\t\tret = -EFAULT;\n'
           '\t\tif (first_time == true) {\n'
           '\t\t\tspin_lock_irqsave(\n'
           '\t\t\t\t&qseecom.registered_app_list_lock, flags);\n'
           '\t\t\tlist_del(&entry->list);\n'
           '\t\t\tspin_unlock_irqrestore(\n'
           '\t\t\t\t&qseecom.registered_app_list_lock, flags);\n'
           '\t\t\tkzfree(entry);\n'
           '\t\t}\n'
           '\t}\n')
    new = ('\tload_img_req.app_id = app_id;\n'
           '\tif (legacy) {\n'
           '\t\tmemset(&legacy_req, 0, sizeof(legacy_req));\n'
           '\t\tlegacy_req.mdt_len = load_img_req.mdt_len;\n'
           '\t\tlegacy_req.img_len = load_img_req.img_len;\n'
           '\t\tlegacy_req.ifd_data_fd = load_img_req.ifd_data_fd;\n'
           '\t\tmemcpy(legacy_req.img_name, load_img_req.img_name,\n'
           '\t\t\t\t\tsizeof(legacy_req.img_name));\n'
           '\t\tlegacy_req.app_id = app_id;\n'
           '\t}\n'
           '\tif ((legacy && copy_to_user(argp, &legacy_req, sizeof(legacy_req))) ||\n'
           '\t    (!legacy && copy_to_user(argp, &load_img_req, sizeof(load_img_req)))) {\n'
           '\t\tpr_err("copy_to_user failed\\n");\n'
           '\t\tret = -EFAULT;\n'
           '\t\tif (first_time == true) {\n'
           '\t\t\tspin_lock_irqsave(\n'
           '\t\t\t\t&qseecom.registered_app_list_lock, flags);\n'
           '\t\t\tlist_del(&entry->list);\n'
           '\t\t\tspin_unlock_irqrestore(\n'
           '\t\t\t\t&qseecom.registered_app_list_lock, flags);\n'
           '\t\t\tkzfree(entry);\n'
           '\t\t}\n'
           '\t}\n')
    assert old in s, 'load_app end block missing'
    s = s.replace(old, new, 1)

    old = ('static int qseecom_query_app_loaded(struct qseecom_dev_handle *data,\n'
           '\t\t\t\t\tvoid __user *argp)\n{\n\n\tint32_t ret;\n')
    new = ('static int qseecom_query_app_loaded(struct qseecom_dev_handle *data,\n'
           '\t\t\t\t\tvoid __user *argp, bool legacy)\n{\n\n\tint32_t ret;\n'
           '\tstruct qseecom_qseos_app_load_query_legacy legacy_req;\n')
    assert old in s, 'query sig missing'
    s = s.replace(old, new, 1)

    old = ('\t/* Copy the relevant information needed for loading the image */\n'
           '\tif (copy_from_user(&query_req,\n'
           '\t\t\t\t(void __user *)argp,\n'
           '\t\t\t\tsizeof(struct qseecom_qseos_app_load_query))) {\n'
           '\t\tpr_err("copy_from_user failed\\n");\n'
           '\t\treturn -EFAULT;\n'
           '\t}\n')
    new = ('\t/* Copy the relevant information needed for loading the image */\n'
           '\tmemset(&query_req, 0, sizeof(query_req));\n'
           '\tif (legacy) {\n'
           '\t\tif (copy_from_user(&legacy_req, (void __user *)argp,\n'
           '\t\t\t\t\tsizeof(legacy_req))) {\n'
           '\t\t\tpr_err("copy_from_user failed\\n");\n'
           '\t\t\treturn -EFAULT;\n'
           '\t\t}\n'
           '\t\tmemcpy(query_req.app_name, legacy_req.app_name,\n'
           '\t\t\t\t\tsizeof(legacy_req.app_name));\n'
           '\t\tquery_req.app_id = legacy_req.app_id;\n'
           '\t} else if (copy_from_user(&query_req,\n'
           '\t\t\t\t(void __user *)argp,\n'
           '\t\t\t\tsizeof(struct qseecom_qseos_app_load_query))) {\n'
           '\t\tpr_err("copy_from_user failed\\n");\n'
           '\t\treturn -EFAULT;\n'
           '\t}\n')
    assert old in s, 'query copy block missing'
    s = s.replace(old, new, 1)

    old = ('\t\tif (copy_to_user(argp, &query_req, sizeof(query_req))) {\n'
           '\t\t\tpr_err("copy_to_user failed\\n");\n'
           '\t\t\treturn -EFAULT;\n'
           '\t\t}\n')
    new = ('\t\tif (legacy) {\n'
           '\t\t\tmemset(&legacy_req, 0, sizeof(legacy_req));\n'
           '\t\t\tmemcpy(legacy_req.app_name, query_req.app_name,\n'
           '\t\t\t\t\tsizeof(legacy_req.app_name));\n'
           '\t\t\tlegacy_req.app_id = query_req.app_id;\n'
           '\t\t\tif (copy_to_user(argp, &legacy_req, sizeof(legacy_req))) {\n'
           '\t\t\t\tpr_err("copy_to_user failed\\n");\n'
           '\t\t\t\treturn -EFAULT;\n'
           '\t\t\t}\n'
           '\t\t} else if (copy_to_user(argp, &query_req, sizeof(query_req))) {\n'
           '\t\t\tpr_err("copy_to_user failed\\n");\n'
           '\t\t\treturn -EFAULT;\n'
           '\t\t}\n')
    assert old in s, 'query copy_to_user missing'
    s = s.replace(old, new, 1)

    old = '\tcase QSEECOM_IOCTL_LOAD_APP_REQ: {\n'
    new = '\tcase QSEECOM_IOCTL_LOAD_APP_REQ:\n\tcase QSEECOM_IOCTL_LOAD_APP_REQ_LEGACY: {\n'
    assert old in s, 'load case missing'
    s = s.replace(old, new, 1)
    old = '\t\tret = qseecom_load_app(data, argp);\n'
    new = '\t\tret = qseecom_load_app(data, argp, cmd == QSEECOM_IOCTL_LOAD_APP_REQ_LEGACY);\n'
    assert old in s, 'load call missing'
    s = s.replace(old, new, 1)
    old = '\tcase QSEECOM_IOCTL_APP_LOADED_QUERY_REQ: {\n'
    new = '\tcase QSEECOM_IOCTL_APP_LOADED_QUERY_REQ:\n\tcase QSEECOM_IOCTL_APP_LOADED_QUERY_REQ_LEGACY: {\n'
    assert old in s, 'query case missing'
    s = s.replace(old, new, 1)
    old = '\t\tret = qseecom_query_app_loaded(data, argp);\n'
    new = '\t\tret = qseecom_query_app_loaded(data, argp, cmd == QSEECOM_IOCTL_APP_LOADED_QUERY_REQ_LEGACY);\n'
    assert old in s, 'query call missing'
    s = s.replace(old, new, 1)
    open(p, 'w').write(s)
    print('patched qseecom.c')

p = 'kernel/arch/arm64/configs/lineageos_a37f_defconfig'
s = open(p).read()
for c in ['CONFIG_IP_NF_NAT=y', 'CONFIG_IP6_NF_NAT=y', 'CONFIG_IP_NF_TARGET_MASQUERADE=y', 'CONFIG_IP6_NF_TARGET_MASQUERADE=y', 'CONFIG_IP_NF_TARGET_REDIRECT=y', 'CONFIG_IP_NF_TARGET_NETMAP=y']:
    if c not in s:
        if not s.endswith('\n'):
            s += '\n'
        s += c + '\n'
open(p, 'w').write(s)
print('patched defconfig NAT')

# ---- A1 Goodix gt9xx_qc touchscreen wiring (4.4 tree) ----
p = 'kernel/drivers/input/touchscreen/Kconfig'
s = open(p).read()
if 'TOUCHSCREEN_GT9XX_QC' not in s:
    anchor = 'endif\nsource "drivers/input/touchscreen/synaptics_oppo/Kconfig"'
    assert anchor in s, 'touch Kconfig anchor missing'
    block = ('config TOUCHSCREEN_GT9XX_QC\n'
             '\tbool "Goodix touchpanel (Wingtech variant)"\n'
             '\tdepends on I2C\n'
             '\thelp\n'
             '\t  Say Y here if you have a Goodix GT9xx touchscreen.\n\n'
             'source "drivers/input/touchscreen/gt9xx_qc/Kconfig"\n\n')
    s = s.replace(anchor, block + anchor, 1)
    open(p, 'w').write(s)
    print('patched touchscreen Kconfig')

p = 'kernel/drivers/input/touchscreen/Makefile'
s = open(p).read()
if 'gt9xx_qc/' not in s:
    if not s.endswith('\n'):
        s += '\n'
    s += 'obj-$(CONFIG_TOUCHSCREEN_GT9XX_QC) += gt9xx_qc/\n'
    open(p, 'w').write(s)
    print('patched touchscreen Makefile')

p = 'kernel/arch/arm64/configs/lineageos_a37f_defconfig'
s = open(p).read()
for c in ['CONFIG_TOUCHSCREEN_GT9XX_QC=y', 'CONFIG_GT9XX_TOUCHPANEL_QC_DRIVER=y']:
    if c not in s:
        if not s.endswith('\n'):
            s += '\n'
        s += c + '\n'
open(p, 'w').write(s)
print('patched touchscreen defconfig')

# ---- gt9xx_qc 4.4 API fixes ----
gp = 'kernel/drivers/input/touchscreen/gt9xx_qc/gt9xx.c'
if os.path.exists(gp):
    s = open(gp).read()
    s2 = s.replace('usleep(RESET_DELAY_T3_US);', 'usleep_range(RESET_DELAY_T3_US, RESET_DELAY_T3_US + 100);')
    s2 = s2.replace('DEVICE_ATTR(gesture, 0666,', 'DEVICE_ATTR(gesture, 0664,')
    if s2 != s:
        open(gp, 'w').write(s2)
        print('patched gt9xx.c for 4.4 (usleep_range / sysfs 0664)')

# ---- 4.4 mdss: fix uapi/kernel pipe_type enum mismatch (PIPE_TYPE_DMA was rejected as CURSOR) ----
mp = 'kernel/drivers/video/fbdev/msm/mdss_mdp_overlay.c'
if os.path.exists(mp):
    s = open(mp).read()
    old = 'if ((req->pipe_type == MDSS_MDP_PIPE_TYPE_CURSOR) &&'
    if old in s:
        s = s.replace(old, 'if ((req->pipe_type == PIPE_TYPE_CURSOR) &&', 1)
        open(mp, 'w').write(s)
        print('patched mdss cursor pipe_type check')

# ---- I/O scheduler: default CFQ (noop caused high iowait under MediaScanner/UI) + slice_idle=0 ----
p = 'kernel/arch/arm64/configs/lineageos_a37f_defconfig'
s = open(p).read()
if 'CONFIG_DEFAULT_NOOP=y' in s:
    s = s.replace('CONFIG_DEFAULT_NOOP=y',
                  '# CONFIG_DEFAULT_NOOP is not set\n'
                  'CONFIG_DEFAULT_CFQ=y\n'
                  'CONFIG_IOSCHED_CFQ=y\n'
                  'CONFIG_IOSCHED_DEADLINE=y')
    for line in ['CONFIG_DEFAULT_CFQ=y', 'CONFIG_IOSCHED_CFQ=y', 'CONFIG_IOSCHED_DEADLINE=y']:
        if line not in s:
            s += line + '\n'
    open(p, 'w').write(s)
    print('patched defconfig: default iosched CFQ')

p = 'kernel/block/cfq-iosched.c'
if os.path.exists(p):
    s = open(p).read()
    if 'static int cfq_slice_idle = HZ / 125;' in s:
        s = s.replace('static int cfq_slice_idle = HZ / 125;',
                      'static int cfq_slice_idle = 0;', 1)
        open(p, 'w').write(s)
        print('patched cfq_slice_idle=0')

# ---- silence verbose KGSL pr_info spam (GPU wake logs 17 lines per resume) ----
for gpuf in ['kernel/drivers/gpu/msm/adreno.c',
             'kernel/drivers/gpu/msm/adreno_a3xx.c']:
    if os.path.exists(gpuf):
        s = open(gpuf).read()
        if 'pr_info(' in s:
            s = s.replace('pr_info(', 'pr_debug(')
            open(gpuf, 'w').write(s)
            print('silenced pr_info in', gpuf)

# ---- MSM IOMMU v1 backport from CAF 3.18 (A1 KGSL/MDSS SMMU support) ----
p = 'kernel/drivers/iommu/Kconfig'
s = open(p).read()
if 'config MSM_IOMMU\n' not in s:
    block = (
        'config MSM_IOMMU\n'
        '\tbool "MSM IOMMU Support"\n'
        '\tselect IOMMU_API\n'
        '\thelp\n'
        '\t  Support for the IOMMUs found on certain Qualcomm SoCs.\n\n'
        'config MSM_IOMMU_V1\n'
        '\tbool "MSM IOMMUv1 Support"\n'
        '\tdepends on MSM_IOMMU\n'
        '\tselect IOMMU_API\n'
        '\thelp\n'
        '\t  Support for the IOMMUs (v1) found on certain Qualcomm SoCs.\n\n'
    )
    anchor = 'endif # IOMMU_SUPPORT'
    assert anchor in s, 'IOMMU Kconfig anchor missing'
    s = s.replace(anchor, block + anchor, 1)
    open(p, 'w').write(s)
    print('patched iommu Kconfig')

p = 'kernel/drivers/iommu/Makefile'
s = open(p).read()
if 'CONFIG_MSM_IOMMU' not in s:
    if not s.endswith('\n'):
        s += '\n'
    s += 'obj-$(CONFIG_MSM_IOMMU) += msm_iommu.o msm_iommu_domains.o msm_iommu_mapping.o\n'
    s += 'obj-$(CONFIG_MSM_IOMMU_V1) += msm_iommu-v1.o msm_iommu_dev-v1.o msm_iommu_sec.o\n'
    s += 'obj-$(CONFIG_MSM_IOMMU_V1) += msm_iommu_pagetable_aarch64.o\n'
    open(p, 'w').write(s)
    print('patched iommu Makefile')

p = 'kernel/arch/arm64/configs/lineageos_a37f_defconfig'
s = open(p).read()
lines = s.splitlines()
def _setopt(k, v):
    global lines
    lines = [l for l in lines if not l.startswith('CONFIG_%s=' % k)
             and l != '# CONFIG_%s is not set' % k]
    lines.append('# CONFIG_%s is not set' % k if v == 'n'
                 else 'CONFIG_%s=%s' % (k, v))
_setopt('ARM_SMMU', 'n')
_setopt('MSM_IOMMU', 'y')
_setopt('MSM_IOMMU_V1', 'y')
open(p, 'w').write('\n'.join(lines) + '\n')
print('patched defconfig: MSM_IOMMU_V1=y, ARM_SMMU=n')

p = 'kernel/drivers/gpu/msm/kgsl_mmu.h'
if os.path.exists(p):
    s = open(p).read()
    if '#ifdef CONFIG_QCOM_IOMMU' in s:
        s = s.replace('#ifdef CONFIG_QCOM_IOMMU', '#ifdef CONFIG_MSM_IOMMU', 1)
        open(p, 'w').write(s)
        print('patched kgsl_mmu.h guard to CONFIG_MSM_IOMMU')

# ---- mdss_fb: cont_splash_enabled permanently blocked ALL backlight updates ----
p = 'kernel/drivers/video/fbdev/msm/mdss_fb.c'
if os.path.exists(p):
    s = open(p).read()
    old = ('\tif ((((mdss_fb_is_power_off(mfd) && mfd->dcm_state != DCM_ENTER)\n'
           '\t\t|| !mfd->allow_bl_update) && !IS_CALIB_MODE_BL(mfd)) ||\n'
           '\t\tmfd->panel_info->cont_splash_enabled) {')
    new = ('\tif (((mdss_fb_is_power_off(mfd) && mfd->dcm_state != DCM_ENTER)\n'
           '\t\t|| !mfd->allow_bl_update) && !IS_CALIB_MODE_BL(mfd)) {')
    if old in s:
        s = s.replace(old, new, 1)
        open(p, 'w').write(s)
        print('patched mdss_fb.c: cont_splash no longer blocks backlight')
    elif 'cont_splash_enabled) {' in s:
        print('mdss_fb backlight patch pattern found variant; check needed')

# ---- clear cont_splash_enabled after overlay handoff so wake resets panel ----
p = 'kernel/drivers/video/fbdev/msm/mdss_mdp_overlay.c'
if os.path.exists(p):
    s = open(p).read()
    if 'DSH splash handoff complete' not in s:
        anchor = '\tmdp5_data->dyn_pu_state = mfd->panel_info->partial_update_enabled;'
        assert anchor in s, 'mdss overlay handoff anchor missing'
        add = ('\t/* DSH splash handoff complete: allow wake panel reset & backlight */\n'
               '\tif (mfd->panel_info->cont_splash_enabled)\n'
               '\t\tmfd->panel_info->cont_splash_enabled = false;\n')
        s = s.replace(anchor, add + anchor, 1)
        open(p, 'w').write(s)
        print('patched mdss_mdp_overlay.c: clear cont_splash_enabled after handoff')

# ---- 4.4 dev_archdata has no .mapping unless ARM64_DMA_USE_IOMMU ----
p = 'kernel/drivers/iommu/msm_dma_iommu_mapping.c'
if os.path.exists(p):
    s = open(p).read()
    old = ('\tif (map->dev && map->dev->archdata.mapping)\n'
           '\t\tdma_unmap_sg(map->dev, &map->sgl, 1, map->dir);')
    if old in s and '#ifdef CONFIG_ARM64_DMA_USE_IOMMU' not in s:
        new = ('#ifdef CONFIG_ARM64_DMA_USE_IOMMU\n' + old + '\n#endif')
        s = s.replace(old, new, 1)
        open(p, 'w').write(s)
        print('patched msm_dma_iommu_mapping.c archdata.mapping guard')

# ---- adapt CAF 3.18 MSM IOMMU to 4.4 iommu_domain/API ----
import glob as _glob
for _f in _glob.glob('kernel/drivers/iommu/msm_iommu*.c'):
    _s = open(_f).read()
    _s2 = _s.replace('domain->priv', 'domain->iova_cookie')
    _s2 = _s2.replace('->base->priv', '->base->iova_cookie')
    if _s2 != _s:
        open(_f, 'w').write(_s2)
        print('adapted domain private field in', _f)

p = 'kernel/include/linux/iommu.h'
s = open(p).read()
if 'DOMAIN_ATTR_COHERENT_HTW_DISABLE' not in s:
    anchor = '\tDOMAIN_ATTR_MAX,\n'
    assert anchor in s, 'DOMAIN_ATTR_MAX anchor missing'
    s = s.replace(anchor, '\tDOMAIN_ATTR_COHERENT_HTW_DISABLE,\n' + anchor, 1)
    open(p, 'w').write(s)
    print('added DOMAIN_ATTR_COHERENT_HTW_DISABLE to iommu.h')

p = 'kernel/drivers/iommu/msm_iommu_domains.c'
if os.path.exists(p):
    s = open(p).read()
    old_fn = ('struct iommu_domain *msm_iommu_domain_find(const char *name)\n'
              '{\n'
              '\tstruct iommu_group *group = iommu_group_find(name);\n'
              '\n'
              '\tif (!group)\n'
              '\t\treturn NULL;\n'
              '\treturn iommu_group_get_iommudata(group);\n'
              '}')
    new_fn = ('struct iommu_domain *msm_iommu_domain_find(const char *name)\n'
              '{\n'
              '\tstruct rb_node *n;\n'
              '\tstruct msm_iova_data *node;\n'
              '\tstruct iommu_domain *found = NULL;\n'
              '\n'
              '\tif (!name)\n'
              '\t\treturn NULL;\n'
              '\tmutex_lock(&domain_mutex);\n'
              '\tfor (n = rb_first(&domain_root); n; n = rb_next(n)) {\n'
              '\t\tstruct msm_iommu_priv *priv;\n'
              '\t\tnode = rb_entry(n, struct msm_iova_data, node);\n'
              '\t\tif (!node->domain)\n'
              '\t\t\tcontinue;\n'
              '\t\tpriv = node->domain->iova_cookie;\n'
              '\t\tif (priv && priv->client_name &&\n'
              '\t\t    !strcmp(priv->client_name, name)) {\n'
              '\t\t\tfound = node->domain;\n'
              '\t\t\tbreak;\n'
              '\t\t}\n'
              '\t}\n'
              '\tmutex_unlock(&domain_mutex);\n'
              '\treturn found;\n'
              '}')
    if old_fn in s:
        s = s.replace(old_fn, new_fn, 1)
        open(p, 'w').write(s)
        print('replaced iommu_group_find with domain_root lookup')
    elif 'iommu_group_find' in s:
        print('WARN: iommu_group_find still present in msm_iommu_domains.c')

# ---- 4.4 iommu_ops uses domain_alloc/domain_free instead of domain_init/domain_destroy ----
p = 'kernel/drivers/iommu/msm_iommu-v1.c'
if os.path.exists(p):
    s = open(p).read()
    if '.domain_alloc = msm_iommu_domain_alloc' not in s:
        anchor = 'static struct iommu_ops msm_iommu_ops = {'
        assert anchor in s, 'msm_iommu_ops anchor missing'
        wrappers = (
            'static struct iommu_domain *msm_iommu_domain_alloc(unsigned type)\n'
            '{\n'
            '\tstruct iommu_domain *domain;\n'
            '\n'
            '\tif (type != IOMMU_DOMAIN_UNMANAGED)\n'
            '\t\treturn NULL;\n'
            '\tdomain = kzalloc(sizeof(*domain), GFP_KERNEL);\n'
            '\tif (!domain)\n'
            '\t\treturn NULL;\n'
            '\tif (msm_iommu_domain_init(domain)) {\n'
            '\t\tkfree(domain);\n'
            '\t\treturn NULL;\n'
            '\t}\n'
            '\treturn domain;\n'
            '}\n'
            '\n'
            'static void msm_iommu_domain_free(struct iommu_domain *domain)\n'
            '{\n'
            '\tmsm_iommu_domain_destroy(domain);\n'
            '\tkfree(domain);\n'
            '}\n'
            '\n'
        )
        s = s.replace(anchor, wrappers + anchor, 1)
        old = ('\t.domain_init = msm_iommu_domain_init,\n'
               '\t.domain_destroy = msm_iommu_domain_destroy,\n')
        new = ('\t.domain_alloc = msm_iommu_domain_alloc,\n'
               '\t.domain_free = msm_iommu_domain_free,\n')
        assert old in s, 'domain_init/destroy ops fields missing'
        s = s.replace(old, new, 1)
        s = s.replace('\t.map_range = msm_iommu_map_range,\n'
                      '\t.unmap_range = msm_iommu_unmap_range,\n', '')
        open(p, 'w').write(s)
        print('adapted msm_iommu-v1.c ops to 4.4 domain_alloc/domain_free')

# ---- adapt msm_iommu_sec.c to 4.4 scm_get_feat_version + iommu_ops ----
p = 'kernel/drivers/iommu/msm_iommu_sec.c'
if os.path.exists(p):
    s = open(p).read()
    old = '\tversion = scm_get_feat_version(SCM_SVC_MP);\n'
    if old in s:
        new = ('\t{\n'
               '\t\tu64 _ver = 0;\n'
               '\t\tif (scm_get_feat_version(SCM_SVC_MP, &_ver))\n'
               '\t\t\t_ver = 0;\n'
               '\t\tversion = (u32)_ver;\n'
               '\t}\n')
        s = s.replace(old, new, 1)
        print('adapted scm_get_feat_version(SCM_SVC_MP) for 4.4')
    old = '\t\tu32 ver = scm_get_feat_version(SCM_SVC_SEC_CAMERA);\n'
    if old in s:
        new = ('\t\tu32 ver = 0;\n'
               '\t\tu64 _ver = 0;\n'
               '\t\tif (!scm_get_feat_version(SCM_SVC_SEC_CAMERA, &_ver))\n'
               '\t\t\tver = (u32)_ver;\n')
        s = s.replace(old, new, 1)
        print('adapted scm_get_feat_version(SCM_SVC_SEC_CAMERA) for 4.4')
    if '.domain_alloc = msm_iommu_sec_domain_alloc' not in s:
        anchor = 'static struct iommu_ops msm_iommu_ops = {'
        assert anchor in s, 'sec iommu_ops anchor missing'
        wrappers = (
            'static struct iommu_domain *msm_iommu_sec_domain_alloc(unsigned type)\n'
            '{\n'
            '\tstruct iommu_domain *domain;\n'
            '\n'
            '\tif (type != IOMMU_DOMAIN_UNMANAGED)\n'
            '\t\treturn NULL;\n'
            '\tdomain = kzalloc(sizeof(*domain), GFP_KERNEL);\n'
            '\tif (!domain)\n'
            '\t\treturn NULL;\n'
            '\tif (msm_iommu_domain_init(domain)) {\n'
            '\t\tkfree(domain);\n'
            '\t\treturn NULL;\n'
            '\t}\n'
            '\treturn domain;\n'
            '}\n'
            '\n'
            'static void msm_iommu_sec_domain_free(struct iommu_domain *domain)\n'
            '{\n'
            '\tmsm_iommu_domain_destroy(domain);\n'
            '\tkfree(domain);\n'
            '}\n'
            '\n'
        )
        s = s.replace(anchor, wrappers + anchor, 1)
        old = ('\t.domain_init = msm_iommu_domain_init,\n'
               '\t.domain_destroy = msm_iommu_domain_destroy,\n')
        new = ('\t.domain_alloc = msm_iommu_sec_domain_alloc,\n'
               '\t.domain_free = msm_iommu_sec_domain_free,\n')
        assert old in s, 'sec domain_init/destroy ops missing'
        s = s.replace(old, new, 1)
        s = s.replace('\t.map_range = msm_iommu_map_range,\n', '')
        s = s.replace('\t.unmap_range = msm_iommu_unmap_range,\n', '')
        print('adapted msm_iommu_sec.c ops to 4.4 domain_alloc/domain_free')
    open(p, 'w').write(s)

# ---- prima: cfg80211_vendor_event_alloc >=3.18 needs wdev argument ----
p = 'kernel/drivers/staging/prima/CORE/HDD/inc/wlan_hdd_cfg80211.h'
if os.path.exists(p):
    s = open(p).read()
    old = '    return cfg80211_vendor_event_alloc(wiphy, approxlen, event_idx, gfp);\n'
    if old in s:
        new = ('#if (LINUX_VERSION_CODE >= KERNEL_VERSION(3,18,0))\n'
               '    return cfg80211_vendor_event_alloc(wiphy, wdev, approxlen, event_idx, gfp);\n'
               '#else\n'
               '    return cfg80211_vendor_event_alloc(wiphy, approxlen, event_idx, gfp);\n'
               '#endif\n')
        s = s.replace(old, new, 1)
        open(p, 'w').write(s)
        print('patched prima cfg80211_vendor_event_alloc wdev arg')

# ---- prima: 4.4 removed STATION_INFO_ASSOC_REQ_IES flag ----
p = 'kernel/drivers/staging/prima/CORE/HDD/src/wlan_hdd_hostapd.c'
if os.path.exists(p):
    s = open(p).read()
    old = 'staInfo->filled |= STATION_INFO_ASSOC_REQ_IES;'
    if old in s:
        s = s.replace(old,
                      '/* 4.4: nl80211 checks assoc_req_ies_len directly */', 1)
        open(p, 'w').write(s)
        print('patched prima STATION_INFO_ASSOC_REQ_IES for 4.4')

# ---- prima: 4.4 cfg80211_connect_bss has extra timeout_reason arg ----
p = 'kernel/drivers/staging/prima/CORE/HDD/src/wlan_hdd_main.c'
if os.path.exists(p):
    s = open(p).read()
    old = ('cfg80211_connect_bss(dev, bssid, bss, req_ie, req_ie_len,\n'
           '        resp_ie, resp_ie_len, status, gfp);')
    new = ('cfg80211_connect_bss(dev, bssid, bss, req_ie, req_ie_len,\n'
           '        resp_ie, resp_ie_len, status, gfp,\n'
           '        NL80211_TIMEOUT_UNSPECIFIED);')
    if old in s:
        s = s.replace(old, new, 1)
        open(p, 'w').write(s)
        print('patched prima cfg80211_connect_bss timeout_reason for 4.4')

# ---- prima: 4.4 rate_info.bw replaces RATE_INFO_FLAGS_40/80; STATION_INFO_* -> BIT(NL80211_STA_INFO_*) ----
import re as _re
p = 'kernel/drivers/staging/prima/CORE/HDD/src/wlan_hdd_cfg80211.c'
if os.path.exists(p):
    s = open(p).read()
    s2 = s.replace('sinfo->txrate.flags |= RATE_INFO_FLAGS_80_MHZ_WIDTH;',
                   'sinfo->txrate.bw = RATE_INFO_BW_80;')
    s2 = s2.replace('sinfo->txrate.flags |= RATE_INFO_FLAGS_40_MHZ_WIDTH;',
                    'sinfo->txrate.bw = RATE_INFO_BW_40;')
    if s2 != s:
        open(p, 'w').write(s2)
        s = s2
        print('patched prima txrate 40/80 bw for 4.4')
    if 'RATE_INFO_FLAGS_80_MHZ_WIDTH' in s or 'RATE_INFO_FLAGS_40_MHZ_WIDTH' in s:
        defs = ('#ifndef RATE_INFO_FLAGS_40_MHZ_WIDTH\n'
                '#define RATE_INFO_FLAGS_40_MHZ_WIDTH BIT(2)\n'
                '#endif\n'
                '#ifndef RATE_INFO_FLAGS_80_MHZ_WIDTH\n'
                '#define RATE_INFO_FLAGS_80_MHZ_WIDTH BIT(3)\n'
                '#endif\n')
        if '#define RATE_INFO_FLAGS_80_MHZ_WIDTH' not in s:
            s = defs + s
            open(p, 'w').write(s)
            print('added legacy RATE_INFO_FLAGS_40/80 compat macros (vendor attr)')

_sta_map = {}
for _n in ['INACTIVE_TIME', 'RX_BYTES', 'TX_BYTES', 'LLID', 'PLID',
           'PLINK_STATE', 'SIGNAL', 'TX_BITRATE', 'RX_PACKETS',
           'TX_PACKETS', 'TX_RETRIES', 'TX_FAILED', 'SIGNAL_AVG',
           'RX_BITRATE', 'BSS_PARAM', 'CONNECTED_TIME', 'STA_FLAGS',
           'BEACON_LOSS', 'RX_BYTES64', 'TX_BYTES64', 'RX_DROP_MISC']:
    _sta_map['STATION_INFO_' + _n] = 'BIT(NL80211_STA_INFO_' + _n + ')'
_sta_re = _re.compile(r'\bSTATION_INFO_[A-Z0-9_]+\b')
for _f in _glob.glob('kernel/drivers/staging/prima/**/*.c', recursive=True):
    _s = open(_f, errors='ignore').read()
    if 'STATION_INFO_' not in _s:
        continue
    def _rep(m):
        k = m.group(0)
        return _sta_map.get(k, k)
    _s2 = _sta_re.sub(_rep, _s)
    if _s2 != _s:
        open(_f, 'w').write(_s2)
        print('mapped STATION_INFO_* -> BIT(NL80211_STA_INFO_*) in', _f)









