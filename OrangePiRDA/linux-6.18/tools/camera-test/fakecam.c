// SPDX-License-Identifier: GPL-2.0-only
/*
 * Test only: an I2C bus with a pretended GC2035 (0x3c) and OV2640 (0x30), which
 * answer only with the right power, reset and clock, plus two tests that need
 * interrupts off: pictures without a pause, and samples of the sensor clock.
 */
#include <linux/debugfs.h>
#include <linux/delay.h>
#include <linux/i2c.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/vmalloc.h>
#include "pattern.h"
#define V BIT(13)
#define H BIT(14)
#define P BIT(15)
#define NS 16384
struct chip {
	u8 addr, pagereg, pagemask;
	u8 r[4][256];
	int page;
	u32 writes, reads, naks;
};
struct fake {
	struct i2c_adapter adap;
	void __iomem *gpio, *cam, *sc;
	struct chip c[2];
	struct dentry *d;
	u32 samples[NS][2];
	int play_bytes;
};
static bool powered(struct fake *f)
{
	u32 g = readl(f->gpio + 0x0c), oen = readl(f->gpio);
	/* RESET (10) high, PWDN (11) low, clock out on, clock gate on */
	return (g & BIT(10)) && !(g & BIT(11)) && (readl(f->sc + 0x84) & 4) &&
	       (readl(f->cam + 0x28) & 1) && !(oen & 0xc00);
}
static int fake_xfer(struct i2c_adapter *a, struct i2c_msg *m, int n)
{
	struct fake *f = i2c_get_adapdata(a);
	struct chip *c = NULL;
	int i, k;
	static u8 ptr;
	for (i = 0; i < 2; i++)
		if (f->c[i].addr == m->addr)
			c = &f->c[i];
	if (!c)
		return -ENXIO;
	if (!powered(f)) {
		c->naks++;
		return -ENXIO;
	}
	for (i = 0; i < n; i++) {
		if (m[i].flags & I2C_M_RD) {
			for (k = 0; k < m[i].len; k++) {
				m[i].buf[k] = ptr == c->pagereg ?
						      c->page :
						      c->r[c->page][ptr];
				ptr++;
				c->reads++;
			}
		} else if (m[i].len) {
			ptr = m[i].buf[0];
			for (k = 1; k < m[i].len; k++, ptr++) {
				if (ptr == c->pagereg)
					c->page = m[i].buf[k] & c->pagemask;
				else
					c->r[c->page][ptr] = m[i].buf[k];
				c->writes++;
			}
		}
	}
	return n;
}
static u32 fake_func(struct i2c_adapter *a)
{
	return I2C_FUNC_I2C | I2C_FUNC_SMBUS_EMUL;
}
static const struct i2c_algorithm algo = { .xfer = fake_xfer,
					   .functionality = fake_func };
static int chips_show(struct seq_file *s, void *x)
{
	struct fake *f = s->private;
	int i, p, r;
	for (i = 0; i < 2; i++) {
		struct chip *c = &f->c[i];
		seq_printf(
			s,
			"chip %02x: powered %d, %u writes, %u reads, %u naks, page %d\n",
			c->addr, powered(f), c->writes, c->reads, c->naks,
			c->page);
		for (p = 0; p <= c->pagemask && c->writes; p++)
			for (r = 0; r < 256; r++)
				seq_printf(s, "%s%02x%s",
					   r % 32	? " " :
					   p * 1000 + r ? "" :
							  "",
					   c->r[p][r],
					   r % 32 == 31 ? "\n" : "");
	}
	return 0;
}
DEFINE_SHOW_ATTRIBUTE(chips);
/*
 * "n first last short lack": n pictures of 160x120 YUYV with interrupts off. first: they are on for
 * the first 10 lines. last: on again after 10 lines of the last one. short: this one lacks "lack" bytes.
 */
static ssize_t play_write(struct file *file, const char __user *u, size_t len,
			  loff_t *o)
{
	struct fake *f = file_inode(file)->i_private;
	int n, fr, y, x, first = 0, last = 0, shortf = -1, lack = 960;
	unsigned long fl;
	char t[32] = {};
	void __iomem *set = f->gpio + 0x10, *clr = f->gpio + 0x14;
	bool off = false;
	if (len >= sizeof(t) || copy_from_user(t, u, len))
		return -EFAULT;
	if (sscanf(t, "%d %d %d %d %d", &n, &first, &last, &shortf, &lack) <
		    1 ||
	    n < 1 || n > 4)
		return -EINVAL;
	writel(V | H | P, clr);
	writel(V | H | P | 0xff0000, f->gpio + 4);
	if (!first) {
		local_irq_save(fl);
		off = true;
	}
	for (fr = 0; fr < n; fr++) {
		for (x = 0; x < 8; x++) {
			writel(P, set);
			writel(P, clr);
		}
		writel(V, set);
		for (x = 0; x < 16; x++) {
			writel(P, set);
			writel(P, clr);
		}
		for (y = 0; y < 120; y++) {
			int w = 320;
			if (fr == shortf)
				w = clamp(38400 - lack - y * 320, 0, 320);
			if (!w)
				break;
			if (first && !fr && y == 10) {
				local_irq_save(fl);
				off = true;
			}
			if (last && fr == n - 1 && y == 10 && off) {
				local_irq_restore(fl);
				off = false;
			}
			writel(H, set);
			for (x = 0; x < w; x++) {
				u32 d = pat_mem(0, y * 320 + x, fr + 100);
				writel(P | (~d & 0xff) << 16, clr);
				writel(d << 16, set);
				writel(P, set);
			}
			writel(P, clr);
			writel(H, clr);
			for (x = 0; x < 8; x++) {
				writel(P, set);
				writel(P, clr);
			}
		}
		writel(V, clr);
	}
	for (x = 0; x < 8; x++) {
		writel(P, set);
		writel(P, clr);
	}
	if (off)
		local_irq_restore(fl);
	writel(V | H | P | 0xff0000, f->gpio + 8);
	return len;
}
static const struct file_operations play_fops = { .owner = THIS_MODULE,
						  .open = simple_open,
						  .write = play_write };
/* the level of the clock pin with the time in CPU cycles */
static ssize_t clk_read(struct file *file, char __user *u, size_t len,
			loff_t *o)
{
	struct fake *f = file_inode(file)->i_private;
	unsigned long fl;
	int i;
	u32 t, v, pmcr;
	if (!*o) {
		local_irq_save(fl);
		asm volatile("mrc p15, 0, %0, c9, c12, 0" : "=r"(pmcr));
		asm volatile(
			"mcr p15, 0, %0, c9, c12, 0" ::"r"((pmcr & ~8) | 1));
		asm volatile("mcr p15, 0, %0, c9, c12, 1" ::"r"(BIT(31)));
		isb();
		for (i = 0; i < NS; i++) {
			v = readl(f->gpio + 0x0c);
			isb();
			asm volatile("mrc p15, 0, %0, c9, c13, 0" : "=r"(t));
			f->samples[i][0] = t;
			f->samples[i][1] = v;
			if (i % 3 == 0)
				ndelay(30 + i % 17 * 7);
		}
		local_irq_restore(fl);
	}
	return simple_read_from_buffer(u, len, o, f->samples,
				       sizeof(f->samples));
}
static const struct file_operations clk_fops = { .owner = THIS_MODULE,
						 .open = simple_open,
						 .read = clk_read };
static int fake_probe(struct platform_device *pd)
{
	struct fake *f = devm_kzalloc(&pd->dev, sizeof(*f), GFP_KERNEL);
	int ret;
	if (!f)
		return -ENOMEM;
	f->gpio = devm_ioremap(&pd->dev, 0x20931000, 0x1000);
	f->cam = devm_ioremap(&pd->dev, 0x20000000, 0x1000);
	f->sc = devm_ioremap(&pd->dev, 0x20900000, 0x1000);
	if (!f->gpio || !f->cam || !f->sc)
		return -ENOMEM;
	f->c[0] = (struct chip){ .addr = 0x3c, .pagereg = 0xfe, .pagemask = 3 };
	f->c[1] = (struct chip){ .addr = 0x30, .pagereg = 0xff, .pagemask = 1 };
	for (ret = 0; ret < 4; ret++) {
		f->c[0].r[ret][0xf0] = 0x20;
		f->c[0].r[ret][0xf1] = 0x35;
	}
	f->c[1].r[1][0x0a] = 0x26;
	f->c[1].r[1][0x0b] = 0x42;
	f->c[1].r[1][0x1c] = 0x7f;
	f->c[1].r[1][0x1d] = 0xa2;
	strscpy(f->adap.name, "fake camera bus", sizeof(f->adap.name));
	f->adap.owner = THIS_MODULE;
	f->adap.algo = &algo;
	f->adap.dev.parent = &pd->dev;
	f->adap.dev.of_node = pd->dev.of_node;
	i2c_set_adapdata(&f->adap, f);
	platform_set_drvdata(pd, f);
	f->d = debugfs_create_dir("fakecam", NULL);
	debugfs_create_file("chips", 0400, f->d, f, &chips_fops);
	debugfs_create_file("play_irqoff", 0200, f->d, f, &play_fops);
	debugfs_create_file("clock", 0400, f->d, f, &clk_fops);
	ret = i2c_add_adapter(&f->adap);
	if (ret)
		debugfs_remove(f->d);
	return ret;
}
static void fake_remove(struct platform_device *pd)
{
	struct fake *f = platform_get_drvdata(pd);
	i2c_del_adapter(&f->adap);
	debugfs_remove(f->d);
}
static const struct of_device_id ids[] = { { .compatible =
						     "i96-test,camera-bus" },
					   {} };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver drv = { .probe = fake_probe,
				      .remove = fake_remove,
				      .driver = { .name = "fakecam",
						  .of_match_table = ids } };
module_platform_driver(drv);
MODULE_DESCRIPTION("Test only");
MODULE_LICENSE("GPL");
