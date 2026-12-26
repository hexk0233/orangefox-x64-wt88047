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

# 1) PHY retention polarity compared with the working 3.10 / CAF 4.4 driver:
#    enter retention clears PHY_RETEN, exit retention sets it.  The old 4.4
#    driver had these two writes inverted, so the first runtime resume put the
#    USB PHY into retention and every later ULPI access timed out.
patch('kernel/drivers/usb/phy/phy-msm-usb.c', [
(
"""\tif (motg->pdata->phy_type == SNPS_28NM_INTEGRATED_PHY &&
\t\t\tmotg->pdata->otg_control == OTG_PMIC_CONTROL)
\t\twritel(readl(addr) | PHY_RETEN, addr);

\tif (motg->bus_clks[2])""",
"""\tif (motg->pdata->phy_type == SNPS_28NM_INTEGRATED_PHY &&
\t\t\tmotg->pdata->otg_control == OTG_PMIC_CONTROL)
\t\twritel(readl(addr) & ~PHY_RETEN, addr);

\tif (motg->bus_clks[2])""", 'suspend enters PHY retention (clear PHY_RETEN)'),
(
"""\t\tmsm_hsusb_ldo_set_mode(motg, 1);
\t\tmsm_hsusb_config_vddcx(motg, 1);
\t\twritel(readl(addr) & ~PHY_RETEN, addr);
\t}""",
"""\t\tmsm_hsusb_ldo_set_mode(motg, 1);
\t\tmsm_hsusb_config_vddcx(motg, 1);
\t\twritel(readl(addr) | PHY_RETEN, addr);
\t}""", 'resume exits PHY retention (set PHY_RETEN)'),
])

# 2) Clamp USB charging current to the DT ibatsafe-ma value.  BC1.2 DCP uses
#    IDEV_CHG_MAX (1500mA) while A1's charger safety limit is 1440mA.
patch('kernel/drivers/power/supply/qcom/qpnp-linear-charger.c', [
(
"""static void qpnp_lbc_set_current(struct qpnp_lbc_chip *chip, int current_ma)
{
\tpr_debug("USB present=%d current_ma=%dmA\\n", chip->usb_present,
\t\t\t\t\t\tcurrent_ma);

\tif (current_ma <= 2 && get_prop_batt_present(chip)) {""",
"""static void qpnp_lbc_set_current(struct qpnp_lbc_chip *chip, int current_ma)
{
\tpr_debug("USB present=%d current_ma=%dmA\\n", chip->usb_present,
\t\t\t\t\t\tcurrent_ma);

\tif (chip->cfg_safe_current > 0 && current_ma > chip->cfg_safe_current)
\t\tcurrent_ma = chip->cfg_safe_current;

\tif (current_ma <= 2 && get_prop_batt_present(chip)) {""",
'clamp USB current to ibatsafe-ma'),
])

# 3) Display wake fixes:
#    a) continuous-splash flag skipped the real panel reset sequence on every
#       later panel-on; run the reset sequence explicitly on mdss_dsi_on().
#    b) For video-mode panels the LP-mode on-command list was sent in the
#       UNBLANK event, before the video timing engine was enabled.  On 8916
#       the command DMA only completes while the video engine is running, so
#       send the on-commands in PANEL_ON (after timegen is enabled), same as
#       the HS-mode on-command path.
patch('kernel/drivers/video/fbdev/msm/mdss_dsi.c', [
(
"""\tcase MDSS_EVENT_LINK_READY:
\t\tif (ctrl_pdata->refresh_clk_rate)
\t\t\trc = mdss_dsi_clk_refresh(pdata,
\t\t\t\tctrl_pdata->update_phy_timing);

\t\trc = mdss_dsi_on(pdata);
\t\tbreak;""",
"""\tcase MDSS_EVENT_LINK_READY:
\t\tif (ctrl_pdata->refresh_clk_rate)
\t\t\trc = mdss_dsi_clk_refresh(pdata,
\t\t\t\tctrl_pdata->update_phy_timing);

\t\trc = mdss_dsi_on(pdata);
\t\tmdss_dsi_op_mode_config(pdata->panel_info.mipi.mode, pdata);
\t\tbreak;""", 'restore DSI op mode after panel on'),
(
"""\tif (mipi->lp11_init) {
\t\tif (mdss_dsi_pinctrl_set_state(ctrl_pdata, true))
\t\t\tpr_debug("reset enable: pinctrl not enabled\\n");
\t\tmdss_dsi_panel_reset(pdata, 1);
\t}""",
"""\tif (mipi->lp11_init) {
\t\tbool cs = pdata->panel_info.cont_splash_enabled;
\t\tif (mdss_dsi_pinctrl_set_state(ctrl_pdata, true))
\t\t\tpr_debug("reset enable: pinctrl not enabled\\n");
\t\tpdata->panel_info.cont_splash_enabled = false;
\t\tmdss_dsi_panel_reset(pdata, 1);
\t\tpdata->panel_info.cont_splash_enabled = cs;
\t}""", 'force panel hardware reset on resume'),
(
"""\tcase MDSS_EVENT_UNBLANK:
\t\tif (ctrl_pdata->on_cmds.link_state == DSI_LP_MODE)
\t\t\trc = mdss_dsi_unblank(pdata);
\t\tbreak;""",
"""\tcase MDSS_EVENT_UNBLANK:
\t\t/* on-commands are deferred to PANEL_ON so the video engine runs */
\t\tbreak;""", 'defer LP on-commands until PANEL_ON'),
(
"""\tcase MDSS_EVENT_PANEL_ON:
\t\tctrl_pdata->ctrl_state |= CTRL_STATE_MDP_ACTIVE;
\t\tif (ctrl_pdata->on_cmds.link_state == DSI_HS_MODE)
\t\t\trc = mdss_dsi_unblank(pdata);
\t\tpdata->panel_info.esd_rdy = true;
\t\tbreak;""",
"""\tcase MDSS_EVENT_PANEL_ON:
\t\tctrl_pdata->ctrl_state |= CTRL_STATE_MDP_ACTIVE;
\t\trc = mdss_dsi_unblank(pdata);
\t\tpdata->panel_info.esd_rdy = true;
\t\tbreak;""", 'send on-commands after timing engine enabled'),
])
print('display/charger/usb-retention patches applied')
