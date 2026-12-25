#!/usr/bin/env python3
import os

def patch(path, replacements):
    if not os.path.exists(path):
        raise SystemExit('missing ' + path)
    s = open(path).read()
    for old, new, tag in replacements:
        n = s.count(old)
        if n != 1:
            raise SystemExit('%s: anchor %s count=%d' % (path, tag, n))
        s = s.replace(old, new, 1)
        print('%s: patched %s' % (os.path.basename(path), tag))
    open(path, 'w').write(s)

# 1) USB: usb_hs_system_clk_src freq table on 8916 only contains 80MHz.
# Calling clk_set_rate(..., 60000000) fails with -EINVAL, leaving the RCG
# unconfigured (rcg_clk_enable warning) and ULPI access timing out later.
# 2) USB resume: msm_otg_suspend disables sleep/xo/bus clocks, but resume
# only re-enabled pclk/clk/core_clk; re-enable the rest too.
patch('kernel/drivers/usb/phy/phy-msm-usb.c', [
(
"""\tclk_set_rate(motg->clk, 60000000);""",
"""\t/* usb_hs_system_clk_src freq table only has 80MHz on 8916 */
\tif (clk_set_rate(motg->clk, 80000000))
\t\tdev_err(&pdev->dev, "failed to set usb core clock to 80MHz\\n");""",
'usb core clock 80MHz'),
(
"""\tclk_prepare_enable(motg->pclk);
\tclk_prepare_enable(motg->clk);
\tif (!IS_ERR(motg->core_clk))
\t\tclk_prepare_enable(motg->core_clk);

\tif (motg->pdata->phy_type == SNPS_28NM_INTEGRATED_PHY &&""",
"""\tclk_prepare_enable(motg->pclk);
\tclk_prepare_enable(motg->clk);
\tif (!IS_ERR(motg->core_clk))
\t\tclk_prepare_enable(motg->core_clk);
\tif (motg->sleep_clk)
\t\tclk_prepare_enable(motg->sleep_clk);
\tif (motg->xo_clk)
\t\tclk_prepare_enable(motg->xo_clk);
\tif (motg->bus_clks[0])
\t\tclk_prepare_enable(motg->bus_clks[0]);
\tif (motg->bus_clks[1])
\t\tclk_prepare_enable(motg->bus_clks[1]);
\tif (motg->bus_clks[2])
\t\tclk_prepare_enable(motg->bus_clks[2]);

\tif (motg->pdata->phy_type == SNPS_28NM_INTEGRATED_PHY &&""",
'resume re-enable sleep/xo/bus clocks'),
])

# 3) A1 stock 3.10 defconfig has CONFIG_MSM_PRESERVE_MEM=y, which forces a
# warm reset on every reboot. 4.4's msm-poweroff hard-resets by default,
# losing the PMIC SOFT_RB_SPARE/restart reason that the A1 LK reads.
# Force warm reset and log the IMEM readback to verify.
patch('kernel/drivers/power/reset/msm-poweroff.c', [
(
"""\t/* Hard reset the PMIC unless memory contents must be maintained. */
\tif (need_warm_reset) {""",
"""\t/* A1 stock defconfig has CONFIG_MSM_PRESERVE_MEM=y: force warm reset
\t * so the PMIC SOFT_RB_SPARE / IMEM restart reason survives for LK. */
\tneed_warm_reset = true;

\t/* Hard reset the PMIC unless memory contents must be maintained. */
\tif (need_warm_reset) {""",
'force warm reset for restart reason'),
(
"""\tflush_cache_all();

\t/*outer_flush_all is not supported by 64bit kernel*/""",
"""\tif (restart_reason)
\t\tpr_info("msm_restart_prepare: cmd=%s warm=%d imem=0x%08x\\n",
\t\t\tcmd ? cmd : "(null)", need_warm_reset,
\t\t\t__raw_readl((void __iomem *)restart_reason));

\tflush_cache_all();

\t/*outer_flush_all is not supported by 64bit kernel*/""",
'restart reason readback log'),
(
"""\tset_dload_mode(0);
\tscm_disable_sdi();
\tqpnp_pon_system_pwr_off(PON_POWER_OFF_SHUTDOWN);""",
"""\tset_dload_mode(0);
\tscm_disable_sdi();
\tpr_info("qpnp_pon_system_pwr_off(SHUTDOWN) rc=%d\\n",
\t\tqpnp_pon_system_pwr_off(PON_POWER_OFF_SHUTDOWN));""",
'poweroff rc log'),
])
print('power/clock/restart patches applied')
