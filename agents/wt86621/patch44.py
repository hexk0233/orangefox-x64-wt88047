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

import glob as _glob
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










# ---- debug: instrument arm_smmu_device_reset / __arm_smmu_tlb_sync to locate hard lockup ----
p = 'kernel/drivers/iommu/arm-smmu.c'
if os.path.exists(p):
    s = open(p).read()
    old = ('\tpr_info("arm_smmu_device_reset: ENTER smmu=%s\\n", dev_name(smmu->dev));\n'
           '\t/* clear global FSR */\n'
           '\treg = readl_relaxed(ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sGFSR);\n'
           '\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sGFSR);\n')
    new = ('\tpr_info("arm_smmu_device_reset: ENTER smmu=%s\\n", dev_name(smmu->dev));\n'
           '\tpr_info("arm_smmu_reset: opts=0x%x ncb=%d nsmr=%d nclk=%d pwr=%d cref=%d\\n",\n'
           '\t\tsmmu->options, smmu->num_context_banks, smmu->num_mapping_groups,\n'
           '\t\tsmmu->num_clocks, smmu->power_count, smmu->clock_refs_count);\n'
           '\tpr_info("arm_smmu_reset: 1 read GFSR\\n");\n'
           '\treg = readl_relaxed(ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sGFSR);\n'
           '\tpr_info("arm_smmu_reset: 2 GFSR=0x%x\\n", reg);\n'
           '\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sGFSR);\n'
           '\tpr_info("arm_smmu_reset: 2b GFSR cleared\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_reset step 1/2')
    old = ('\t/* Invalidate the TLB, just in case */\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLH);\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLNSNH);\n')
    new = ('\t/* Invalidate the TLB, just in case */\n'
           '\tpr_info("arm_smmu_reset: 3 TLBIALLH+TLBIALLNSNH\\n");\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLH);\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLNSNH);\n'
           '\tpr_info("arm_smmu_reset: 4 TLBI done\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_reset step 3/4')
    old = '\treg = readl_relaxed(ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sCR0);\n'
    new = ('\tpr_info("arm_smmu_reset: 5 read sCR0\\n");\n'
           '\treg = readl_relaxed(ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sCR0);\n'
           '\tpr_info("arm_smmu_reset: 6 sCR0=0x%x\\n", reg);\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_reset step 5/6')
    old = '\t/* Push the button */\n\t__arm_smmu_tlb_sync(smmu);\n'
    new = ('\t/* Push the button */\n'
           '\tpr_info("arm_smmu_reset: 7 tlb_sync\\n");\n'
           '\t__arm_smmu_tlb_sync(smmu);\n'
           '\tpr_info("arm_smmu_reset: 8 tlb_sync done\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_reset step 7/8')
    old = ('\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sCR0);\n'
           '\tpr_info("arm_smmu_device_reset: done!\\n");\n')
    new = ('\tpr_info("arm_smmu_reset: 9 write sCR0=0x%x\\n", reg);\n'
           '\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sCR0);\n'
           '\tpr_info("arm_smmu_reset: 10 sCR0 written\\n");\n'
           '\tpr_info("arm_smmu_device_reset: done!\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_reset step 9/10')
    old = ('\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_sTLBGSYNC);\n'
           '\twhile (readl_relaxed(gr0_base + ARM_SMMU_GR0_sTLBGSTATUS)\n'
           '\t       & sTLBGSTATUS_GSACTIVE) {\n')
    new = ('\tpr_info("arm_smmu_tlb_sync: ENTER\\n");\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_sTLBGSYNC);\n'
           '\tpr_info("arm_smmu_tlb_sync: status=0x%x\\n", readl_relaxed(gr0_base + ARM_SMMU_GR0_sTLBGSTATUS));\n'
           '\twhile (readl_relaxed(gr0_base + ARM_SMMU_GR0_sTLBGSTATUS)\n'
           '\t       & sTLBGSTATUS_GSACTIVE) {\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_tlb_sync')
    old = ('\t\tif (++count == TLB_LOOP_TIMEOUT) {\n'
           '\t\t\tdev_err_ratelimited(smmu->dev,\n'
           '\t\t\t"TLB sync timed out -- SMMU may be deadlocked\\n");\n'
           '\t\t\treturn;\n'
           '\t\t}\n')
    new = ('\t\tif (++count == TLB_LOOP_TIMEOUT) {\n'
           '\t\t\tdev_err_ratelimited(smmu->dev,\n'
           '\t\t\t"TLB sync timed out -- SMMU may be deadlocked\\n");\n'
           '\t\t\treturn;\n'
           '\t\t}\n'
           '\t\tif ((count % 100000) == 0)\n'
           '\t\t\tpr_info("arm_smmu_tlb_sync: count=%d status=0x%x\\n", count, readl_relaxed(gr0_base + ARM_SMMU_GR0_sTLBGSTATUS));\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('instrumented arm_smmu_tlb_sync loop')
    open(p, 'w').write(s)

# ---- fix: gfx_iommu needs qcom secure-config-access (use NS alias CR0 0x400 / GFSR 0x448) ----
p = 'kernel/arch/arm/boot/dts/qcom/msm-iommu-v2.dtsi'
if os.path.exists(p):
    s = open(p).read()
    if 'calxeda,smmu-secure-config-access' not in s:
        old = '\t\tqcom,skip-init;\n\t\tqcom,no-smr-check;\n'
        new = ('\t\tqcom,skip-init;\n\t\tqcom,no-smr-check;\n'
               '\t\tcalxeda,smmu-secure-config-access;\n')
        if old in s:
            s = s.replace(old, new, 1)
            open(p, 'w').write(s)
            print('added calxeda,smmu-secure-config-access to gfx_iommu (NS alias regs)')
        else:
            print('WARN: msm-iommu-v2.dtsi anchor not found for secure-config-access')

# ---- diag: skip zero GFSR write, use base+0 CR0 (no secure-config alias), print ID0, relaxed sCR0 write ----
p = 'kernel/arch/arm/boot/dts/qcom/msm-iommu-v2.dtsi'
if os.path.exists(p):
    s = open(p).read()
    if 'calxeda,smmu-secure-config-access;\n' in s:
        s = s.replace('\t\tcalxeda,smmu-secure-config-access;\n', '')
        open(p, 'w').write(s)
        print('removed calxeda secure-config-access (use base+0 regs like 3.10)')
p = 'kernel/drivers/iommu/arm-smmu.c'
if os.path.exists(p):
    s = open(p).read()
    old = '\tpr_info("arm_smmu_reset: 1 read GFSR\\n");\n'
    new = ('\tpr_info("arm_smmu_reset: 0 ID0=0x%x\\n", readl_relaxed(gr0_base + ARM_SMMU_GR0_ID0));\n'
           '\tpr_info("arm_smmu_reset: 1 read GFSR\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('diag ID0 print added')
    old = '\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sGFSR);\n'
    new = '\tif (reg)\n\t\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sGFSR);\n\telse\n\t\tpr_info("arm_smmu_reset: GFSR zero, skip write\\n");\n'
    if old in s:
        s = s.replace(old, new, 1)
        print('diag skipped zero GFSR write')
    old = ('\twritel(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sCR0);\n'
           '\tpr_info("arm_smmu_reset: 10 sCR0 written\\n");\n')
    new = ('\twritel_relaxed(reg, ARM_SMMU_GR0_NS(smmu) + ARM_SMMU_GR0_sCR0);\n'
           '\tpr_info("arm_smmu_reset: 10 sCR0 written(relaxed)\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        print('diag sCR0 write relaxed')
    open(p, 'w').write(s)

# ---- fix: skip TLBIALLH (hypervisor/secure reg) in reset, only TLBIALLNSNH like 3.10 driver ----
p = 'kernel/drivers/iommu/arm-smmu.c'
if os.path.exists(p):
    s = open(p).read()
    old = ('\tpr_info("arm_smmu_reset: 3 TLBIALLH+TLBIALLNSNH\\n");\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLH);\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLNSNH);\n'
           '\tpr_info("arm_smmu_reset: 4 TLBI done\\n");\n')
    new = ('\tpr_info("arm_smmu_reset: 3a TLBIALLNSNH only\\n");\n'
           '\twritel_relaxed(0, gr0_base + ARM_SMMU_GR0_TLBIALLNSNH);\n'
           '\tpr_info("arm_smmu_reset: 3b TLBIALLNSNH done\\n");\n'
           '\tpr_info("arm_smmu_reset: 4 TLBI done\\n");\n')
    if old in s:
        s = s.replace(old, new, 1)
        open(p, 'w').write(s)
        print('patched arm_smmu_reset: skip TLBIALLH, keep TLBIALLNSNH')
    else:
        print('WARN: TLBIALLH instrumentation anchor not found')
