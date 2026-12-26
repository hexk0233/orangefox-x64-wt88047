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

# 1) BC1.2 primary detection: turn off VDP_SRC before secondary detection
# (3.10 driver did this; 4.4 omitted it, leaving D+/D- source conflict on
# DCP chargers and likely misdetecting DCP as CDP/SDP).
# 2) Charger type/current notification: always update usb power_supply type
# even if current value is unchanged, and print set_property results.
# 3) Debug prints in charger detection state machine.
patch('kernel/drivers/usb/phy/phy-msm-usb.c', [
(
"""\tcase SNPS_28NM_INTEGRATED_PHY:
\t\tchg_det = ulpi_read(phy, 0x87);
\t\tret = chg_det & 1;
\t\tbreak;
\tdefault:
\t\tbreak;
\t}
\treturn ret;
}

static void msm_chg_enable_primary_det(struct msm_otg *motg)""",
"""\tcase SNPS_28NM_INTEGRATED_PHY:
\t\tchg_det = ulpi_read(phy, 0x87);
\t\tret = chg_det & 1;
\t\t/* Turn off VDP_SRC before secondary detection (BC1.2, from 3.10 driver) */
\t\tulpi_write(phy, 0x3, 0x86);
\t\tmsleep(20);
\t\tbreak;
\tdefault:
\t\tbreak;
\t}
\treturn ret;
}

static void msm_chg_enable_primary_det(struct msm_otg *motg)""",
'primary_det turn off VDP_SRC'),
(
"""\tif (motg->cur_power == mA)
\t\treturn;

\tdev_info(motg->phy.dev, "Avail curr from USB = %u type=%d\\n", mA, ptype);
\tpsy = power_supply_get_by_name("usb");
\tif (psy) {
\t\tval.intval = ptype;
\t\tpower_supply_set_property(psy, POWER_SUPPLY_PROP_REAL_TYPE, &val);
\t\tif (mA > 0) {
\t\t\tval.intval = mA * 1000;
\t\t\tpower_supply_set_property(psy, POWER_SUPPLY_PROP_CURRENT_MAX, &val);
\t\t}
\t\tpower_supply_put(psy);
\t}
\tmotg->cur_power = mA;
}""",
"""\tif (motg->cur_power != mA)
\t\tdev_info(motg->phy.dev, "Avail curr from USB = %u type=%d\\n", mA, ptype);
\tpsy = power_supply_get_by_name("usb");
\tif (psy) {
\t\tval.intval = ptype;
\t\tdev_info(motg->phy.dev, "notify charger type=%d rc=%d\\n", ptype,
\t\t\tpower_supply_set_property(psy, POWER_SUPPLY_PROP_REAL_TYPE, &val));
\t\tif (mA > 0) {
\t\t\tval.intval = mA * 1000;
\t\t\tdev_info(motg->phy.dev, "notify current=%dmA rc=%d\\n", mA,
\t\t\t\tpower_supply_set_property(psy, POWER_SUPPLY_PROP_CURRENT_MAX, &val));
\t\t}
\t\tpower_supply_put(psy);
\t} else {
\t\tdev_err(motg->phy.dev, "notify charger: usb power_supply not found\\n");
\t}
\tmotg->cur_power = mA;
}""",
'notify charger always update type + log rc'),
(
"""\tcase USB_CHG_STATE_WAIT_FOR_DCD:
\t\tis_dcd = msm_chg_check_dcd(motg);
\t\ttmout = ++motg->dcd_retries == MSM_CHG_DCD_MAX_RETRIES;
\t\tif (is_dcd || tmout) {""",
"""\tcase USB_CHG_STATE_WAIT_FOR_DCD:
\t\tis_dcd = msm_chg_check_dcd(motg);
\t\ttmout = ++motg->dcd_retries == MSM_CHG_DCD_MAX_RETRIES;
\t\tdev_info(phy->dev, "chg: DCD is_dcd=%d retries=%d tmout=%d\\n",
\t\t\tis_dcd, motg->dcd_retries, tmout);
\t\tif (is_dcd || tmout) {""",
'log DCD check'),
(
"""\tcase USB_CHG_STATE_DCD_DONE:
\t\tvout = msm_chg_check_primary_det(motg);
\t\tif (vout) {""",
"""\tcase USB_CHG_STATE_DCD_DONE:
\t\tvout = msm_chg_check_primary_det(motg);
\t\tdev_info(phy->dev, "chg: primary_det vout=%d\\n", vout);
\t\tif (vout) {""",
'log primary detection'),
(
"""\tcase USB_CHG_STATE_PRIMARY_DONE:
\t\tvout = msm_chg_check_secondary_det(motg);
\t\tif (vout)
\t\t\tmotg->chg_type = USB_DCP_CHARGER;
\t\telse
\t\t\tmotg->chg_type = USB_CDP_CHARGER;
\t\tmotg->chg_state = USB_CHG_STATE_SECONDARY_DONE;""",
"""\tcase USB_CHG_STATE_PRIMARY_DONE:
\t\tvout = msm_chg_check_secondary_det(motg);
\t\tdev_info(phy->dev, "chg: secondary_det vout=%d\\n", vout);
\t\tif (vout)
\t\t\tmotg->chg_type = USB_DCP_CHARGER;
\t\telse
\t\t\tmotg->chg_type = USB_CDP_CHARGER;
\t\tmotg->chg_state = USB_CHG_STATE_SECONDARY_DONE;""",
'log secondary detection'),
(
"""\tcase USB_CHG_STATE_DETECTED:
\t\tmsm_chg_block_off(motg);
\t\tdev_dbg(phy->dev, "charger = %d\\n", motg->chg_type);
\t\tschedule_work(&motg->sm_work);""",
"""\tcase USB_CHG_STATE_DETECTED:
\t\tmsm_chg_block_off(motg);
\t\tdev_info(phy->dev, "chg: detected type=%d\\n", motg->chg_type);
\t\tschedule_work(&motg->sm_work);""",
'log detected charger type'),
])
print('BC1.2 charger detection patch applied')
