#!/usr/bin/env python3
import sys, os

def patch(path, replacements, optional=False):
    if not os.path.exists(path):
        if optional:
            print('skip missing', path); return
        raise SystemExit('missing ' + path)
    s = open(path).read()
    for old, new, tag in replacements:
        n = s.count(old)
        if n != 1:
            raise SystemExit('%s: anchor %s count=%d' % (path, tag, n))
        s = s.replace(old, new, 1)
        print('%s: patched %s' % (os.path.basename(path), tag))
    open(path, 'w').write(s)

# 1) FunctionFS shutdown panic: 4.4 android.c callback must unbind synchronously (like 3.10)
patch('kernel/drivers/usb/gadget/android.c', [
(
"""\tmutex_lock(&dev->mutex);
\tdev->ffs_ready = false;
\tmutex_unlock(&dev->mutex);
}

static void android_work""",
"""\tmutex_lock(&dev->mutex);
\tdev->ffs_ready = false;
\tif (dev->enabled && dev->cdev)
\t\tandroid_disable(dev);
\tmutex_unlock(&dev->mutex);
}

static void android_work""", 'ffs_closed_callback disables gadget'),
(
"""\tdev->config_added = true;
\tusb_gadget_connect(cdev->gadget);
\tdev->enabled = true;
\tdev->connected = true;

\tschedule_work(&dev->work);""",
"""\tdev->config_added = true;
\tusb_gadget_connect(cdev->gadget);
\tdev->enabled = true;

\tschedule_work(&dev->work);""", 'android_enable no fake connected'),
(
"""static int android_bind_config(struct usb_configuration *c)
{
	struct android_dev *dev = g_android_dev;
	char *buf, *name;""",
"""static int (*composite_setup_func)(struct usb_gadget *gadget,
\t\t\t\t   const struct usb_ctrlrequest *c);

static int android_setup(struct usb_gadget *gadget,
\t\t\t const struct usb_ctrlrequest *c)
{
\tstruct usb_composite_dev *cdev = get_gadget_data(gadget);
\tstruct android_dev *dev = g_android_dev;
\tbool prev_configured = cdev->config ? true : false;
\tbool do_work = false;
\tunsigned long flags;
\tint value;

\tvalue = composite_setup_func(gadget, c);

\tspin_lock_irqsave(&cdev->lock, flags);
\tif (!dev->connected) {
\t\tdev->connected = true;
\t\tdo_work = true;
\t} else if (c->bRequest == USB_REQ_SET_CONFIGURATION &&
\t\t   cdev->config && !prev_configured) {
\t\tdo_work = true;
\t}
\tspin_unlock_irqrestore(&cdev->lock, flags);
\tif (do_work)
\t\tschedule_work(&dev->work);
\treturn value;
}

static int android_bind_config(struct usb_configuration *c)
{
	struct android_dev *dev = g_android_dev;
	char *buf, *name;""", 'android_setup wrapper'),
(
"""\tplatform_set_drvdata(pdev, dev);
\tpr_info("android_usb: registered successfully\\n");""",
"""\tcomposite_setup_func = android_usb_driver.gadget_driver.setup;
\tandroid_usb_driver.gadget_driver.setup = android_setup;
\tplatform_set_drvdata(pdev, dev);
\tpr_info("android_usb: registered successfully\\n");""", 'install setup hook'),
])

# also guard f_fs_data_clear BUG_ON as defense-in-depth
patch('kernel/drivers/usb/gadget/function/f_fs.c', [
(
"""\tif (ffs->gadget)
\t\tpr_err("%s: ffs:%pK ffs->gadget= %pK, ffs->flags= %lu\\n",
\t\t\t\t__func__, ffs, ffs->gadget, ffs->flags);
\tBUG_ON(ffs->gadget);""",
"""\tif (ffs->gadget) {
\t\tpr_err("%s: ffs:%pK still bound to gadget %pK, defer cleanup\\n",
\t\t\t\t__func__, ffs, ffs->gadget);
\t\treturn;
\t}""", 'ffs_data_clear no BUG'),
])

# 2) VBUS extcon + gate peripheral start on real VBUS
patch('kernel/drivers/usb/phy/phy-msm-usb.c', [
(
"""\tpr_info("msm_phy_notify_connect: manual_pullup=%d speed=%d\\n",
\t\tmotg->manual_pullup, speed);

\tif (motg->manual_pullup) {""",
"""\tpr_info("msm_phy_notify_connect: manual_pullup=%d speed=%d\\n",
\t\tmotg->manual_pullup, speed);

\tif (!test_bit(B_SESS_VLD, &motg->inputs)) {
\t\tpr_info("msm_phy_notify_connect: VBUS absent, skip manual pullup\\n");
\t\treturn 0;
\t}

\tif (motg->manual_pullup) {""", 'notify_connect gated by VBUS'),
(
"""\t\tusb_gadget_vbus_connect(phy->otg->gadget);
\t} else {
\t\tdev_dbg(phy->dev, "gadget off\\n");
\t\tusb_gadget_vbus_disconnect(phy->otg->gadget);""",
"""\t\tif (test_bit(B_SESS_VLD, &motg->inputs))
\t\t\tmsm_phy_notify_connect(phy, phy->otg->gadget->speed);
\t\tusb_gadget_vbus_connect(phy->otg->gadget);
\t} else {
\t\tdev_dbg(phy->dev, "gadget off\\n");
\t\tusb_gadget_vbus_disconnect(phy->otg->gadget);
\t\tmsm_phy_notify_disconnect(phy, 0);""", 'start_peripheral manual pullup on real VBUS'),
(
"""\tcase USB_DR_MODE_OTG:
\tcase USB_DR_MODE_PERIPHERAL:
\t\tset_bit(ID, &motg->inputs);
\t\tset_bit(B_SESS_VLD, &motg->inputs);
\t\tbreak;""",
"""\tcase USB_DR_MODE_OTG:
\tcase USB_DR_MODE_PERIPHERAL:
\t\tset_bit(ID, &motg->inputs);
\t\tif (!motg->vbus.extcon)
\t\t\tset_bit(B_SESS_VLD, &motg->inputs);
\t\tbreak;""", 'init_sm keep extcon VBUS state'),
(
"""\tif (pdata->mode == USB_DR_MODE_PERIPHERAL) {
\t\tset_bit(ID, &motg->inputs);
\t\tset_bit(B_SESS_VLD, &motg->inputs);
\t}""",
"""\tif (pdata->mode == USB_DR_MODE_PERIPHERAL) {
\t\tset_bit(ID, &motg->inputs);
\t\tif (IS_ERR(ext_vbus))
\t\t\tset_bit(B_SESS_VLD, &motg->inputs);
\t}""", 'read_dt keep extcon VBUS state'),
(
"""\tif (event)
\t\tset_bit(B_SESS_VLD, &motg->inputs);
\telse
\t\tclear_bit(B_SESS_VLD, &motg->inputs);

\tif (test_bit(B_SESS_VLD, &motg->inputs)) {""",
"""\tif (event)
\t\tset_bit(B_SESS_VLD, &motg->inputs);
\telse
\t\tclear_bit(B_SESS_VLD, &motg->inputs);

\tpr_info("msm_otg_vbus_notifier: vbus=%lu\\n", event);

\tif (test_bit(B_SESS_VLD, &motg->inputs)) {""", 'vbus notifier log'),
])

# 3) DT: wire charger extcon to usb_otg
patch('kernel/arch/arm/boot/dts/qcom/msm8916.dtsi', [
(
"""\t\tqcom,hsusb-otg-otg-control = <2>;
\t\tqcom,hsusb-otg-disable-reset;""",
"""\t\tqcom,hsusb-otg-otg-control = <2>;
\t\textcon = <&pm8916_chg>;
\t\tqcom,hsusb-otg-disable-reset;""", 'usb_otg extcon phandle'),
])


# 4) UDC: do not force vbus_active on probe; do not touch suspended controller without VBUS
patch('kernel/drivers/usb/chipidea/udc.c', [
(
r"""	pm_runtime_get_sync(&ci->gadget.dev);
	ci->vbus_active = 1;
	spin_lock_irqsave(&ci->lock, flags);
	hw_device_reset(ci);
	retval = hw_device_state(ci, ci->ep0out->qh.dma);
	spin_unlock_irqrestore(&ci->lock, flags);
	usb_udc_vbus_handler(&ci->gadget, true);

	if (retval)
		pm_runtime_put_sync(&ci->gadget.dev);

	return retval;""",
r"""	pm_runtime_get_sync(&ci->gadget.dev);
	if (ci->vbus_active) {
		spin_lock_irqsave(&ci->lock, flags);
		hw_device_reset(ci);
	} else {
		usb_udc_vbus_handler(&ci->gadget, false);
		pm_runtime_put_sync(&ci->gadget.dev);
		return retval;
	}

	retval = hw_device_state(ci, ci->ep0out->qh.dma);
	spin_unlock_irqrestore(&ci->lock, flags);
	if (retval)
		pm_runtime_put_sync(&ci->gadget.dev);

	return retval;""", 'ci_udc_start only start hw when VBUS active'),
(
r"""	pr_info("ci_udc_pullup: is_on=%d, usb_phy=%p\n", is_on, ci->usb_phy);

	if (is_on) {
		ci_hdrc_enter_lpm(ci, false);""",
r"""	pr_info("ci_udc_pullup: is_on=%d, usb_phy=%p\n", is_on, ci->usb_phy);

	if (is_on && !ci->vbus_active) {
		pr_info("ci_udc_pullup: vbus inactive, defer pullup");
		return 0;
	}
	if (!is_on && !ci->vbus_active) {
		pr_info("ci_udc_pullup: already disconnected, skip");
		return 0;
	}

	if (is_on)
		pm_runtime_get_sync(&ci->gadget.dev);

	if (is_on) {
		ci_hdrc_enter_lpm(ci, false);""", 'ci_udc_pullup defer without VBUS'),
(
r"""		if (ci->vbus_active) {
			ci->vbus_active = 0;
			usb_udc_vbus_handler(&ci->gadget, false);
		}
	}

	return 0;
}""",
r"""		if (ci->vbus_active) {
			ci->vbus_active = 0;
			usb_udc_vbus_handler(&ci->gadget, false);
		}
	}

	if (is_on)
		pm_runtime_put_sync(&ci->gadget.dev);
	return 0;
}""", 'ci_udc_pullup runtime pm put'),
])


# 5) USB state machine: allow unplug in peripheral-only mode, wake PHY on VBUS plug, clear BSV in IRQ
patch('kernel/drivers/usb/phy/phy-msm-usb.c', [
(
r"""		if (motg->pdata->mode != USB_DR_MODE_PERIPHERAL &&
		    (!test_bit(B_SESS_VLD, &motg->inputs) ||
		     !test_bit(ID, &motg->inputs))) {""",
r"""		if (!test_bit(B_SESS_VLD, &motg->inputs) ||
		    (motg->pdata->mode != USB_DR_MODE_PERIPHERAL &&
		     !test_bit(ID, &motg->inputs))) {""", 'B_PERIPHERAL unplug works in peripheral-only mode'),
(
r"""	if (event)
		set_bit(B_SESS_VLD, &motg->inputs);
	else
		clear_bit(B_SESS_VLD, &motg->inputs);

	pr_info("msm_otg_vbus_notifier: vbus=%lu\n", event);""",
r"""	if (event)
		set_bit(B_SESS_VLD, &motg->inputs);
	else
		clear_bit(B_SESS_VLD, &motg->inputs);

	pr_info("msm_otg_vbus_notifier: vbus=%lu\n", event);""", 'vbus notifier runtime get on plug'),
(
r"""		if (otgsc & OTGSC_BSV)
			set_bit(B_SESS_VLD, &motg->inputs);
		else if (motg->pdata->mode != USB_DR_MODE_PERIPHERAL)
			clear_bit(B_SESS_VLD, &motg->inputs);""",
r"""		if (otgsc & OTGSC_BSV)
			set_bit(B_SESS_VLD, &motg->inputs);
		else
			clear_bit(B_SESS_VLD, &motg->inputs);""", 'irq BSV clear in peripheral mode'),
])

# 5b) Charger type detection + notify qpnp-linear-charger usb power_supply
patch('kernel/drivers/usb/phy/phy-msm-usb.c', [
(
"""static void msm_otg_notify_charger(struct msm_otg *motg, unsigned mA)
{
	if (motg->cur_power == mA)
		return;

	/* TODO: Notify PMIC about available current */
	dev_info(motg->phy.dev, "Avail curr from USB = %u\\n", mA);
	motg->cur_power = mA;
}""",
"""static void msm_otg_notify_charger(struct msm_otg *motg, unsigned mA)
{
	int ptype = POWER_SUPPLY_TYPE_UNKNOWN;
	union power_supply_propval val;
	struct power_supply *psy;

	switch (motg->chg_type) {
	case USB_SDP_CHARGER:
		ptype = POWER_SUPPLY_TYPE_USB;
		break;
	case USB_CDP_CHARGER:
		ptype = POWER_SUPPLY_TYPE_USB_CDP;
		break;
	case USB_DCP_CHARGER:
		ptype = POWER_SUPPLY_TYPE_USB_DCP;
		break;
	default:
		ptype = POWER_SUPPLY_TYPE_UNKNOWN;
		break;
	}

	if (motg->cur_power == mA)
		return;

	dev_info(motg->phy.dev, "Avail curr from USB = %u type=%d\\n", mA, ptype);
	psy = power_supply_get_by_name("usb");
	if (psy) {
		val.intval = ptype;
		power_supply_set_property(psy, POWER_SUPPLY_PROP_REAL_TYPE, &val);
		if (mA > 0) {
			val.intval = mA * 1000;
			power_supply_set_property(psy, POWER_SUPPLY_PROP_CURRENT_MAX, &val);
		}
		power_supply_put(psy);
	}
	motg->cur_power = mA;
}""", 'notify charger type/current to linear charger'),
(
"""			case USB_CHG_STATE_UNDEFINED:
				motg->chg_type = USB_SDP_CHARGER;
				motg->chg_state = USB_CHG_STATE_DETECTED;
				msm_otg_notify_charger(motg, IUNIT);
				msm_otg_start_peripheral(otg->usb_phy, 1);
				otg->state = OTG_STATE_B_PERIPHERAL;
				break;""",
"""			case USB_CHG_STATE_UNDEFINED:
				msm_chg_detect_work(&motg->chg_work.work);
				return;""", 'start charger type detection work'),
])

# 6) Reboot / poweroff driver config (qcom,pshold: msm-poweroff.o)
p = 'kernel/arch/arm64/configs/lineageos_a37f_defconfig'
lines = open(p).read().splitlines()
for c in ['CONFIG_POWER_RESET=y', 'CONFIG_POWER_RESET_QCOM=y']:
    key = c.split('=')[0]
    lines = [l for l in lines if not l.startswith(key + '=') and l != '# %s is not set' % key]
    lines.append(c)
open(p, 'w').write('\n'.join(lines) + '\n')
print('enabled CONFIG_POWER_RESET and CONFIG_POWER_RESET_QCOM')

print('USB/FFS patches applied OK')
